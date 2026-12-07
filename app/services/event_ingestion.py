from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, cast

from sqlalchemy.orm import Session

from ..models.event import Event
from ..models.tag import Tag
from .date_extractor import parse_event_date
from .event_dedup import deduplicate_active_events
from .tag_service import classify_event
from .location_normalizer import normalize_location
from ..utils.event_dates import day_start, local_datetime, local_now

SessionFactory = Callable[[], Session]
NotificationAdapter = Callable[[list[dict[str, Any]]], None]
Clock = Callable[[], datetime]
# (title, date, location, source) -> public URL of the generated event card
ThumbnailFn = Callable[[str, datetime | None, str | None, str], str | None]


class IngestionError(RuntimeError):
    """Raised when an ingestion transaction cannot be completed."""


@dataclass(frozen=True)
class ScrapedEvent:
    title: str | None
    url: str | None
    source: str
    description: str | None = None
    date: datetime | str | None = None
    application_deadline: datetime | str | None = None
    location: str | None = None
    image_url: str | None = None

    @classmethod
    def from_mapping(
        cls, payload: Mapping[str, Any], default_source: str
    ) -> "ScrapedEvent":
        return cls(
            title=payload.get("title"),
            url=payload.get("url"),
            source=payload.get("source") or default_source,
            description=payload.get("description"),
            date=payload.get("date"),
            application_deadline=payload.get("application_deadline"),
            location=normalize_location(payload.get("location")),
            image_url=payload.get("image_url"),
        )

    def notification_payload(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "url": self.url,
            "source": self.source,
            "description": self.description,
            "date": self.date,
            "application_deadline": self.application_deadline,
            "location": self.location,
            "image_url": self.image_url,
        }


@dataclass
class IngestionResult:
    new: int = 0
    updated: int = 0
    failed_urls: list[str] = field(default_factory=list)
    notification_error: str | None = None

    @property
    def failed(self) -> int:
        return len(self.failed_urls)

    def summary(self) -> str:
        value = f"New: {self.new}, Updated: {self.updated}"
        if self.failed:
            value += f", Failed: {self.failed}"
        return value


def normalize_date(value: datetime | str | None) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return local_datetime(value)
    if value.strip().casefold() in {"tarih belirtilmemiş", "belirtilmemiş", "-", ""}:
        return None
    parsed = parse_event_date(value)
    return local_datetime(parsed) if parsed else None


class EventIngestion:
    """Persist canonical scraped events and enforce their lifecycle policy."""

    def __init__(
        self,
        session_factory: SessionFactory,
        notification_adapter: NotificationAdapter | None = None,
        clock: Clock = local_now,
        thumbnail_fn: ThumbnailFn | None = None,
        topic_filter: (
            Callable[[str | None, str | None, str | None], bool] | None
        ) = None,
    ):
        self._session_factory = session_factory
        self._notification_adapter = notification_adapter
        self._clock = clock
        self._thumbnail_fn = thumbnail_fn
        self._topic_filter = topic_filter

    def ingest(self, events: Iterable[ScrapedEvent]) -> IngestionResult:
        items = list(events)
        result = IngestionResult()
        db = self._session_factory()
        new_events: list[ScrapedEvent] = []
        created_event_records: list[tuple[Event, ScrapedEvent]] = []

        # Card generation touches the filesystem; run it up front (cache hits
        # are file checks only) so it never happens inside a DB
        # transaction/savepoint. Keyed by event url.
        thumbnails: dict[str, str | None] = {}
        if self._thumbnail_fn:
            for item in items:
                if (
                    not isinstance(item.url, str)
                    or not item.url.strip()
                    or not isinstance(item.title, str)
                    or not item.title.strip()
                    or item.url in thumbnails
                ):
                    continue
                try:
                    card_date = normalize_date(item.date)
                except Exception:
                    card_date = None
                thumbnails[item.url] = self._thumbnail_fn(
                    item.title, card_date, item.location, item.source
                )

        try:
            urls = [item.url for item in items if item.url]
            existing_map: dict[str, Event] = {
                cast(str, event.url): event
                for event in db.query(Event).filter(Event.url.in_(urls)).all()
            }
            all_tags: dict[str, Tag] = {
                str(tag.name): tag for tag in db.query(Tag).all()
            }
            now = self._clock()
            seen_urls: set[str] = set()

            for index, item in enumerate(items):
                if (
                    not isinstance(item.url, str)
                    or not item.url.strip()
                    or not isinstance(item.title, str)
                    or not item.title.strip()
                ):
                    result.failed_urls.append(
                        item.url
                        if isinstance(item.url, str) and item.url
                        else f"<invalid-row:{index}>"
                    )
                    continue
                if item.url in seen_urls:
                    continue
                seen_urls.add(item.url)

                thumbnail_url = thumbnails.get(item.url)

                try:
                    created_event: Event | None = None
                    with db.begin_nested():
                        date_value = normalize_date(item.date)
                        deadline_value = normalize_date(item.application_deadline)
                        existing = existing_map.get(item.url)
                        effective_description = item.description or (
                            cast(str | None, existing.description) if existing else None
                        )
                        topic_allowed = (
                            self._topic_filter(
                                item.title, effective_description, item.source
                            )
                            if self._topic_filter
                            else True
                        )
                        if existing:
                            self._update_event(
                                existing,
                                item,
                                date_value,
                                deadline_value,
                                now,
                                all_tags,
                                thumbnail_url,
                                topic_allowed,
                            )
                        else:
                            created_event = self._create_event(
                                db,
                                item,
                                date_value,
                                deadline_value,
                                now,
                                all_tags,
                                thumbnail_url,
                                topic_allowed,
                            )

                    if created_event is not None:
                        result.new += 1
                        if topic_allowed:
                            created_event_records.append((created_event, item))
                    else:
                        result.updated += 1
                except Exception:
                    result.failed_urls.append(item.url)

            deduplicate_active_events(db)
            new_events = [
                item
                for ev, item in created_event_records
                if ev.canonical_event_id is None
            ]
            db.commit()
        except Exception as exc:
            db.rollback()
            raise IngestionError(str(exc)) from exc
        finally:
            db.close()

        if new_events and self._notification_adapter:
            try:
                self._notification_adapter(
                    [event.notification_payload() for event in new_events]
                )
            except Exception as exc:
                result.notification_error = str(exc)

        return result

    def deactivate_past(self) -> int:
        db = self._session_factory()
        try:
            past_events = (
                db.query(Event)
                .filter(Event.is_active == True, Event.date < day_start(self._clock()))
                .all()
            )
            for event in past_events:
                event.is_active = False  # type: ignore[assignment]
                event.deactivation_reason = "past"  # type: ignore[assignment]
            deduplicate_active_events(db)
            db.commit()
            return len(past_events)
        except Exception as exc:
            db.rollback()
            raise IngestionError(str(exc)) from exc
        finally:
            db.close()

    def reconcile_source(
        self, source: str, grace_period: timedelta = timedelta(days=3)
    ) -> int:
        """Deactivate source events not observed within the grace period."""
        db = self._session_factory()
        cutoff = self._clock() - grace_period
        try:
            stale_events = (
                db.query(Event)
                .filter(
                    Event.source == source,
                    Event.is_active == True,
                    Event.last_seen_at < cutoff,
                )
                .all()
            )
            for event in stale_events:
                event.is_active = False  # type: ignore[assignment]
                event.deactivation_reason = "missing"  # type: ignore[assignment]
            deduplicate_active_events(db)
            db.commit()
            return len(stale_events)
        except Exception as exc:
            db.rollback()
            raise IngestionError(str(exc)) from exc
        finally:
            db.close()

    @staticmethod
    def _update_event(
        event: Event,
        item: ScrapedEvent,
        date_value: datetime | None,
        deadline_value: datetime | None,
        now: datetime,
        all_tags: dict[str, Tag],
        thumbnail_url: str | None = None,
        topic_allowed: bool = True,
    ) -> None:
        event.title = item.title or cast(str, event.title)  # type: ignore[assignment]
        event.description = item.description or cast(  # type: ignore[assignment]
            str | None, event.description
        )
        if date_value is not None:
            event.date = date_value  # type: ignore[assignment]
        effective_date = date_value or cast(datetime | None, event.date)
        if event.deactivation_reason in ("past", "missing", "topic") or event.is_active:
            # Only known automatic lifecycle decisions may be reversed by a scrape.
            event.is_active = topic_allowed and (effective_date is None or effective_date >= day_start(now))  # type: ignore[assignment]
            event.deactivation_reason = (None if event.is_active else "past") if topic_allowed else "topic"  # type: ignore[assignment]
        if deadline_value is not None:
            event.application_deadline = deadline_value  # type: ignore[assignment]
        event.location = item.location or cast(  # type: ignore[assignment]
            str | None, event.location
        )
        event.image_url = item.image_url or cast(  # type: ignore[assignment]
            str | None, event.image_url
        )
        if thumbnail_url:
            # A missing thumbnail_url means card generation failed this run;
            # keep the previous card and let the frontend fall back to the
            # static placeholder if there is none.
            event.thumbnail_url = thumbnail_url  # type: ignore[assignment]
        event.scraped_at = now  # type: ignore[assignment]
        event.last_seen_at = now  # type: ignore[assignment]
        tag_names = classify_event(
            item.title or cast(str, event.title), item.description
        )
        event.tags = [all_tags[name] for name in tag_names if name in all_tags]

    @staticmethod
    def _create_event(
        db: Session,
        item: ScrapedEvent,
        date_value: datetime | None,
        deadline_value: datetime | None,
        now: datetime,
        all_tags: dict[str, Tag],
        thumbnail_url: str | None = None,
        topic_allowed: bool = True,
    ) -> Event:
        event = Event(
            title=item.title,
            description=item.description,
            date=date_value,
            application_deadline=deadline_value,
            location=item.location,
            url=item.url,
            image_url=item.image_url,
            thumbnail_url=thumbnail_url,
            source=item.source,
            is_active=topic_allowed
            and (date_value is None or date_value >= day_start(now)),
            deactivation_reason=(
                "topic"
                if not topic_allowed
                else (
                    "past"
                    if date_value is not None and date_value < day_start(now)
                    else None
                )
            ),
            scraped_at=now,
            last_seen_at=now,
        )
        db.add(event)
        db.flush()
        tag_names = classify_event(item.title or "", item.description)
        event.tags = [all_tags[name] for name in tag_names if name in all_tags]
        return event


def build_event_ingestion() -> EventIngestion:
    from pathlib import Path

    from ..core.config import settings
    from ..core.database import SessionLocal
    from .telegram_service import notify_new_events as notify_telegram
    from . import push_service
    from . import image_pipeline
    from ..utils.topic_policy import announceable

    def notify_all(events: list[dict]) -> None:
        # Everything is listed on the site; only tech-relevant events are announced.
        events = announceable(events)
        if not events:
            return
        notify_telegram(events)
        db = SessionLocal()
        try:
            push_service.notify_new_events(db, events)
        finally:
            db.close()

    thumbnail_dir = Path(settings.thumbnail_dir)

    def make_thumbnail(
        title: str, date: datetime | None, location: str | None, source: str
    ) -> str | None:
        return image_pipeline.ensure_card(
            title,
            date,
            location,
            source,
            thumbnail_dir,
            settings.thumbnail_public_prefix,
        )

    return EventIngestion(
        SessionLocal,
        notify_all,
        thumbnail_fn=make_thumbnail,
    )
