from datetime import datetime, timedelta

from sqlalchemy.orm import sessionmaker

from app.models.event import Event
from app.services.event_dedup import (
    deduplicate_active_events,
    normalize_title_for_dedup,
)
from app.services.event_ingestion import EventIngestion, ScrapedEvent
from app.services.event_lifecycle import history_event_filter, visible_event_filter
from app.utils.event_urls import resolve_event_slug


def _future(days: int = 30, hour: int = 10, minute: int = 0) -> datetime:
    base = datetime.now() + timedelta(days=days)
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0)


def test_normalize_title_preserves_numbers_and_folds_turkish():
    assert normalize_title_for_dedup("Genç Yapay Zekâ Atölyesi · 13–14 yaş") == (
        "genc yapay zeka atolyesi 13 14 yas"
    )
    assert normalize_title_for_dedup("Genç Yapay Zekâ Atölyesi · 15–16 yaş") == (
        "genc yapay zeka atolyesi 15 16 yas"
    )
    assert normalize_title_for_dedup(
        "Product & Marketing Career Days 2027"
    ) == normalize_title_for_dedup("product marketing career days 2027")


def test_dedup_links_dated_over_undated_and_explicit_time_over_midnight(test_db):
    undated = Event(
        title="Yenilikçi Fikirler Kampı",
        url="https://coderspace.io/etkinlikler/yenilikci-fikirler-kampi/",
        source="Coderspace",
        date=None,
        is_active=True,
    )
    dated = Event(
        title="Yenilikçi Fikirler Kampı",
        url="https://www.youthall.com/tr/etkinlikler/yenilikci-fikirler-kampi/",
        source="Youthall",
        date=_future(10, hour=8, minute=30),
        is_active=True,
    )
    timed = Event(
        title="Product & Marketing Career Days 2027",
        url="https://anbeankampus.co/product-marketing-career-days-2027/",
        source="Anbean",
        date=_future(60, hour=9, minute=0),
        is_active=True,
    )
    midnight = Event(
        title="Product & Marketing Career Days 2027",
        url="https://coderspace.io/etkinlikler/product-marketing-career-days-2027/",
        source="Coderspace",
        date=_future(60, hour=0, minute=0),
        is_active=True,
    )
    test_db.add_all([undated, dated, timed, midnight])
    test_db.commit()

    first = deduplicate_active_events(test_db)
    test_db.commit()

    assert first.groups_merged == 2
    assert first.duplicates_linked == 2
    assert first.unlinked == 0

    test_db.refresh(undated)
    test_db.refresh(dated)
    test_db.refresh(timed)
    test_db.refresh(midnight)

    assert dated.canonical_event_id is None
    assert undated.canonical_event_id == dated.id
    assert timed.canonical_event_id is None
    assert midnight.canonical_event_id == timed.id

    # Idempotent on second run
    second = deduplicate_active_events(test_db)
    assert second.groups_merged == 2
    assert second.duplicates_linked == 0
    assert second.unlinked == 0


def test_dedup_does_not_merge_same_source_or_different_dates_or_age_groups(test_db):
    age_13 = Event(
        title="Genç Yapay Zekâ Atölyesi · 13–14 yaş",
        url="https://komunite.com.tr/etkinlikler/genc-yapay-zeka-atolyesi-13-14",
        source="Komünite",
        date=_future(20, hour=10, minute=0),
        is_active=True,
    )
    age_15 = Event(
        title="Genç Yapay Zekâ Atölyesi · 15–16 yaş",
        url="https://komunite.com.tr/etkinlikler/genc-yapay-zeka-atolyesi-15-16",
        source="Komünite",
        date=_future(20, hour=13, minute=30),
        is_active=True,
    )
    same_src_a = Event(
        title="Python Workshop",
        url="https://example.com/py-1",
        source="Kodluyoruz",
        date=_future(15),
        is_active=True,
    )
    same_src_b = Event(
        title="Python Workshop",
        url="https://example.com/py-2",
        source="Kodluyoruz",
        date=_future(15),
        is_active=True,
    )
    far_date_a = Event(
        title="AI Summit Istanbul",
        url="https://source-a.example/ai-summit",
        source="Anbean",
        date=_future(15),
        is_active=True,
    )
    far_date_b = Event(
        title="AI Summit Istanbul",
        url="https://source-b.example/ai-summit",
        source="Youthall",
        date=_future(25),
        is_active=True,
    )
    test_db.add_all([age_13, age_15, same_src_a, same_src_b, far_date_a, far_date_b])
    test_db.commit()

    result = deduplicate_active_events(test_db)
    assert result.groups_merged == 0
    assert result.duplicates_linked == 0


def test_duplicate_hidden_from_public_and_redirects_to_canonical(client, test_db):
    canonical = Event(
        title="Yenilikçi Fikirler Kampı",
        url="https://www.youthall.com/tr/etkinlikler/yenilikci-fikirler-kampi/",
        source="Youthall",
        date=_future(10, hour=8, minute=30),
        is_active=True,
    )
    duplicate = Event(
        title="Yenilikçi Fikirler Kampı",
        url="https://coderspace.io/etkinlikler/yenilikci-fikirler-kampi/",
        source="Coderspace",
        date=None,
        is_active=True,
    )
    test_db.add_all([canonical, duplicate])
    test_db.commit()
    deduplicate_active_events(test_db)
    test_db.commit()

    visible_ids = [
        e.id for e in test_db.query(Event).filter(*visible_event_filter()).all()
    ]
    assert visible_ids == [canonical.id]

    history_ids = [
        e.id for e in test_db.query(Event).filter(history_event_filter()).all()
    ]
    assert history_ids == [canonical.id]

    assert resolve_event_slug(test_db, duplicate.slug).id == canonical.id

    api_resp = client.get("/api/events")
    assert api_resp.status_code == 200
    assert [e["id"] for e in api_resp.json()["events"]] == [canonical.id]

    slug_resp = client.get(f"/events/{duplicate.slug}", follow_redirects=False)
    assert slug_resp.status_code == 301
    assert slug_resp.headers["location"] == f"/events/{canonical.slug}"

    legacy_resp = client.get(f"/etkinlik/{duplicate.id}", follow_redirects=False)
    assert legacy_resp.status_code == 301
    assert legacy_resp.headers["location"] == f"/events/{canonical.slug}"


def test_ingestion_suppresses_notification_for_duplicate_and_unlinks_orphan(
    test_db,
):
    session_factory = sessionmaker(
        autocommit=False, autoflush=False, bind=test_db.get_bind()
    )
    notified: list[list[dict]] = []
    ingestion = EventIngestion(
        session_factory,
        notification_adapter=lambda items: notified.append(items),
    )

    dt = _future(15, hour=10, minute=0)
    r1 = ingestion.ingest(
        [
            ScrapedEvent(
                title="Yenilikçi Fikirler Kampı",
                url="https://www.youthall.com/tr/etkinlikler/yenilikci-fikirler-kampi/",
                source="Youthall",
                date=dt,
            )
        ]
    )
    assert r1.new == 1
    assert len(notified) == 1

    # Second source scrapes the same event without a date: linked, no duplicate alert.
    r2 = ingestion.ingest(
        [
            ScrapedEvent(
                title="Yenilikçi Fikirler Kampı",
                url="https://coderspace.io/etkinlikler/yenilikci-fikirler-kampi/",
                source="Coderspace",
                date=None,
            )
        ]
    )
    assert r2.new == 1
    assert len(notified) == 1  # no second notification!

    # If canonical becomes inactive, the remaining active copy is unlinked cleanly.
    db = session_factory()
    try:
        youthall = db.query(Event).filter(Event.source == "Youthall").one()
        coderspace = db.query(Event).filter(Event.source == "Coderspace").one()
        assert coderspace.canonical_event_id == youthall.id
        youthall.is_active = False
        db.commit()

        res = deduplicate_active_events(db)
        db.commit()
        db.refresh(coderspace)
        assert res.unlinked == 1
        assert coderspace.canonical_event_id is None
    finally:
        db.close()


def test_canonical_stays_put_when_a_more_complete_duplicate_appears(client, test_db):
    """The sitemap URL of a group must not start redirecting on a later run."""
    incumbent = Event(
        title="Yenilikçi Fikirler Kampı",
        url="https://www.youthall.com/tr/etkinlikler/yenilikci-fikirler-kampi/",
        source="Youthall",
        date=_future(10, hour=0, minute=0),
        is_active=True,
    )
    early_duplicate = Event(
        title="Yenilikçi Fikirler Kampı",
        url="https://coderspace.io/etkinlikler/yenilikci-fikirler-kampi/",
        source="Coderspace",
        date=None,
        is_active=True,
    )
    test_db.add_all([incumbent, early_duplicate])
    test_db.commit()
    deduplicate_active_events(test_db)
    test_db.commit()
    test_db.refresh(early_duplicate)
    assert early_duplicate.canonical_event_id == incumbent.id

    # A later scrape brings a richer copy from a third source, and the
    # duplicate that already points at the incumbent gains a deadline.
    richer = Event(
        title="Yenilikçi Fikirler Kampı",
        url="https://anbeankampus.co/yenilikci-fikirler-kampi/",
        source="Anbean",
        date=_future(10, hour=9, minute=30),
        application_deadline=_future(5),
        city="İstanbul",
        description="Ayrıntılı açıklama, en az kırk karakter uzunluğunda bir metin.",
        is_active=True,
    )
    test_db.add(richer)
    early_duplicate.application_deadline = _future(5)
    test_db.commit()

    result = deduplicate_active_events(test_db)
    test_db.commit()
    for ev in (incumbent, early_duplicate, richer):
        test_db.refresh(ev)

    assert incumbent.canonical_event_id is None
    assert early_duplicate.canonical_event_id == incumbent.id
    assert richer.canonical_event_id == incumbent.id
    assert result.unlinked == 0

    sitemap = client.get("/sitemap.xml").text
    assert f"/events/{incumbent.slug}</loc>" in sitemap
    assert f"/events/{richer.slug}</loc>" not in sitemap
    assert (
        client.get(f"/events/{incumbent.slug}", follow_redirects=False).status_code
        == 200
    )


def test_sitemap_event_urls_answer_200_without_redirect(client, test_db):
    canonical = Event(
        title="Product & Marketing Career Days 2027",
        url="https://anbeankampus.co/product-marketing-career-days-2027/",
        source="Anbean",
        date=_future(60, hour=9, minute=0),
        is_active=True,
    )
    duplicate = Event(
        title="Product & Marketing Career Days 2027",
        url="https://coderspace.io/etkinlikler/product-marketing-career-days-2027/",
        source="Coderspace",
        date=_future(60, hour=0, minute=0),
        is_active=True,
    )
    test_db.add_all([canonical, duplicate])
    test_db.commit()
    deduplicate_active_events(test_db)
    test_db.commit()

    import re

    sitemap = client.get("/sitemap.xml").text
    paths = re.findall(r"<loc>https://eventradar\.dev(/events/[^<]+)</loc>", sitemap)
    assert paths
    for path in paths:
        assert client.get(path, follow_redirects=False).status_code == 200, path
