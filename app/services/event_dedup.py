"""Cross-source event deduplication.

Two active events from different sources that share the same normalized title
and compatible dates (within one calendar day, or when at least one date is
missing) are linked by setting ``canonical_event_id`` on the less complete row.

Duplicate rows are never deleted: keeping them in ``events`` ensures future
scrapes match their ``url`` instead of re-inserting and re-announcing them.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
import re
import unicodedata
from typing import cast

from sqlalchemy.orm import Session

from ..models.event import Event

MIN_NORMALIZED_TITLE_LENGTH = 6
_TURKISH_MAP = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iIsSgGuUoOcC")


@dataclass(frozen=True)
class DeduplicationResult:
    """Summary of canonical links changed during one deduplication pass."""

    groups_merged: int = 0
    duplicates_linked: int = 0
    unlinked: int = 0


def normalize_title_for_dedup(title: str | None) -> str:
    """Fold case, Turkish letters and punctuation while preserving digits."""
    if not title:
        return ""
    text = str(title).translate(_TURKISH_MAP)
    text = "".join(
        ch
        for ch in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(ch)
    )
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def dates_compatible(a: datetime | None, b: datetime | None) -> bool:
    """Return True when two event dates could refer to the same occurrence."""
    if a is None or b is None:
        return True
    return abs((a.date() - b.date()).days) <= 1


def are_auto_duplicates(a: Event, b: Event) -> bool:
    """Conservative cross-source duplicate predicate designed for 0 false positives."""
    source_a = str(a.source or "").strip().casefold()
    source_b = str(b.source or "").strip().casefold()
    if not source_a or not source_b or source_a == source_b:
        return False

    norm_a = normalize_title_for_dedup(cast(str | None, a.title))
    if len(norm_a) < MIN_NORMALIZED_TITLE_LENGTH:
        return False
    if norm_a != normalize_title_for_dedup(cast(str | None, b.title)):
        return False

    return dates_compatible(
        cast(datetime | None, a.date),
        cast(datetime | None, b.date),
    )


def event_completeness_score(event: Event) -> tuple[int, int, int, int, int, int, int]:
    """Higher score wins canonical status; ties keep the older row (stable slug)."""
    dt = cast(datetime | None, event.date)
    has_date = 1 if dt is not None else 0
    has_explicit_time = (
        1 if (dt is not None and (dt.hour != 0 or dt.minute != 0)) else 0
    )
    has_deadline = 1 if event.application_deadline is not None else 0
    has_city = 1 if event.city else 0
    has_attendance = 1 if event.attendance else 0
    desc = str(event.description or "").strip()
    has_description = 1 if len(desc) >= 40 else 0
    event_id = int(cast(int, event.id))
    return (
        has_date,
        has_explicit_time,
        has_deadline,
        has_city,
        has_attendance,
        has_description,
        -event_id,
    )


def _connected_components(events: list[Event]) -> list[list[Event]]:
    visited: set[int] = set()
    components: list[list[Event]] = []
    for idx in range(len(events)):
        if idx in visited:
            continue
        stack = [idx]
        visited.add(idx)
        comp_indices = [idx]
        while stack:
            cur = stack.pop()
            for nxt, candidate in enumerate(events):
                if nxt not in visited and are_auto_duplicates(events[cur], candidate):
                    visited.add(nxt)
                    stack.append(nxt)
                    comp_indices.append(nxt)
        components.append([events[i] for i in comp_indices])
    return components


def _pick_winner(component: list[Event]) -> Event:
    """Keep the current canonical of a group; score only picks a new one.

    The canonical event's URL is the one in the sitemap. Re-scoring every run
    let a more complete duplicate take over, so the listed URL started to 301
    and Google reported sitemap pages as "Page with redirect". An event that
    other members already point to stays the winner while it is active.
    """
    ids = {int(cast(int, ev.id)) for ev in component}
    targets = {
        int(cast(int, ev.canonical_event_id))
        for ev in component
        if ev.canonical_event_id is not None
    }
    incumbents = [
        ev
        for ev in component
        if ev.canonical_event_id is None and int(cast(int, ev.id)) in targets & ids
    ]
    return max(incumbents or component, key=event_completeness_score)


def deduplicate_active_events(db: Session) -> DeduplicationResult:
    """Link cross-source duplicates among active events; unlink orphaned rows.

    Does not commit so callers can run it inside an existing transaction.
    """
    active_events: list[Event] = db.query(Event).filter(Event.is_active.is_(True)).all()
    active_by_id = {int(cast(int, ev.id)): ev for ev in active_events}

    # First compute desired canonical_event_id for every active event.
    desired: dict[int, int | None] = {ev_id: None for ev_id in active_by_id}
    buckets: dict[str, list[Event]] = defaultdict(list)
    for ev in active_events:
        key = normalize_title_for_dedup(cast(str | None, ev.title))
        if len(key) >= MIN_NORMALIZED_TITLE_LENGTH:
            buckets[key].append(ev)

    groups_merged = 0
    for bucket in buckets.values():
        if len(bucket) < 2:
            continue
        for component in _connected_components(bucket):
            if len(component) < 2:
                continue
            groups_merged += 1
            winner = _pick_winner(component)
            winner_id = int(cast(int, winner.id))
            desired[winner_id] = None
            for ev in component:
                ev_id = int(cast(int, ev.id))
                if ev_id != winner_id:
                    desired[ev_id] = winner_id

    duplicates_linked = 0
    unlinked = 0
    for ev_id, ev in active_by_id.items():
        current_target = cast(int | None, ev.canonical_event_id)
        new_target = desired[ev_id]
        if current_target == new_target:
            continue
        ev.canonical_event_id = new_target  # type: ignore[assignment]
        if new_target is not None:
            duplicates_linked += 1
        else:
            unlinked += 1

    db.flush()
    return DeduplicationResult(
        groups_merged=groups_merged,
        duplicates_linked=duplicates_linked,
        unlinked=unlinked,
    )
