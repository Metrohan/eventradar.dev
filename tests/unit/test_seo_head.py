import html
import json
import re
from datetime import datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import public
from app.core.database import get_db
from app.models.blog_post import BlogPost
from app.models.event import Event
from app.services.seo_head import (
    DEFAULT_TITLE,
    TITLE_MAX,
    build_head,
    build_home_body,
    page_title,
)

FUTURE = datetime.now() + timedelta(days=10)


def _event(db, **over):
    fields = dict(
        title="Hackathon 2026",
        url="https://youthall.com/events/h",
        source="Youthall",
        date=FUTURE.replace(microsecond=0),
        location="İstanbul",
        description="Güzel bir etkinlik",
        thumbnail_url="/media/thumbnails/card.webp",
    )
    fields.update(over)
    event = Event(**fields)
    db.add(event)
    db.commit()
    return event


def _ld(head, script_id):
    match = re.search(rf'<script id="{script_id}"[^>]*>(.*?)</script>', head, re.S)
    return json.loads(match.group(1)) if match else None


def test_home_is_indexable_with_default_tags_and_bare_canonical(test_db):
    head = build_head("/", test_db)

    assert f"<title>{html.escape(DEFAULT_TITLE)}</title>" in head
    assert 'content="index, follow"' in head
    assert '<link rel="canonical" href="https://eventradar.dev" />' in head


def test_landing_page_has_its_own_title_and_canonical(test_db):
    head = build_head("/hackathonlar/", test_db)  # trailing slash tolerated

    assert "<title>Hackathon Etkinlikleri | TechEventRadar</title>" in head
    assert 'href="https://eventradar.dev/hackathonlar"' in head


@pytest.mark.parametrize(
    "path", ["/yok-boyle-123", "/admin/login", "/etkinlik/abc", ""]
)
def test_unknown_paths_are_noindex_without_canonical(test_db, path):
    head = build_head(path, test_db) if path else build_head("/yok", test_db)

    assert 'content="noindex, follow"' in head
    assert "canonical" not in head
    assert "og:url" not in head


def test_event_head_carries_card_image_canonical_and_json_ld(test_db):
    event = _event(test_db)

    head = build_head(f"/etkinlik/{event.id}", test_db)

    assert "<title>Hackathon 2026 | TechEventRadar</title>" in head
    assert f'href="https://eventradar.dev/events/{event.slug}"' in head
    assert (
        'og:image" content="https://eventradar.dev/media/thumbnails/card.webp"' in head
    )
    schema = _ld(head, "event-jsonld")
    assert schema["startDate"] == FUTURE.replace(microsecond=0).isoformat()
    assert "+" not in schema["startDate"] and "Z" not in schema["startDate"]
    assert schema["eventAttendanceMode"].endswith("OfflineEventAttendanceMode")
    assert schema["location"]["@type"] == "Place"
    assert _ld(head, "breadcrumb-jsonld")["@type"] == "BreadcrumbList"


def test_online_event_is_marked_online(test_db):
    event = _event(test_db, location="Online")

    schema = _ld(build_head(f"/etkinlik/{event.id}", test_db), "event-jsonld")

    assert schema["eventAttendanceMode"].endswith("OnlineEventAttendanceMode")
    assert schema["location"] == {
        "@type": "VirtualLocation",
        "url": "https://youthall.com/events/h",
    }


def _schema(db, **over):
    event = _event(db, **over)
    return _ld(build_head(f"/etkinlik/{event.id}", db), "event-jsonld")


def test_in_person_event_with_known_city_has_a_postal_address(test_db):
    schema = _schema(test_db, location="Kadıköy")

    assert schema["eventAttendanceMode"].endswith("OfflineEventAttendanceMode")
    assert schema["location"] == {
        "@type": "Place",
        "name": "Kadıköy",
        "address": {
            "@type": "PostalAddress",
            "addressLocality": "İstanbul",
            "addressCountry": "TR",
        },
    }


def test_in_person_event_without_a_known_city_keeps_a_text_address(test_db):
    schema = _schema(test_db, location="Boğaziçi Üniversitesi Garant...")

    assert schema["location"]["address"] == "Boğaziçi Üniversitesi Garant..."
    assert schema["eventAttendanceMode"].endswith("OfflineEventAttendanceMode")


def test_hybrid_event_is_mixed_with_a_place_and_a_virtual_location(test_db):
    schema = _schema(test_db, location="Hibrit ( Istanbul & Zoom )")

    assert schema["eventAttendanceMode"].endswith("MixedEventAttendanceMode")
    place, virtual = schema["location"]
    assert place["@type"] == "Place"
    assert place["address"]["addressLocality"] == "İstanbul"
    assert virtual == {
        "@type": "VirtualLocation",
        "url": "https://youthall.com/events/h",
    }


@pytest.mark.parametrize(
    ("location", "mode", "location_type"),
    [
        ("Online", "OnlineEventAttendanceMode", "VirtualLocation"),
        ("İstanbul", "OfflineEventAttendanceMode", "Place"),
    ],
)
def test_event_not_yet_refreshed_keeps_the_old_markup(
    test_db, location, mode, location_type
):
    # A row scraped before the structured fields existed has none of them.
    event = _event(test_db, location=location)
    event.city = event.attendance = event.venue = None
    test_db.commit()

    schema = _ld(build_head(f"/etkinlik/{event.id}", test_db), "event-jsonld")

    assert schema["eventAttendanceMode"].endswith(mode)
    assert schema["location"]["@type"] == location_type
    if location_type == "Place":
        assert schema["location"]["address"] == location  # plain text, as before


def test_event_without_date_gets_no_event_json_ld(test_db):
    event = _event(test_db, date=None)

    head = build_head(f"/etkinlik/{event.id}", test_db)

    assert _ld(head, "event-jsonld") is None
    assert _ld(head, "breadcrumb-jsonld") is not None
    assert 'content="index, follow"' in head


@pytest.mark.parametrize("location", [None, ""])
def test_event_without_location_gets_no_event_json_ld(test_db, location):
    # Google rejects an Event without a location (Search Console: critical
    # "location alanı eksik"); the page stays indexable with its breadcrumb.
    event = _event(test_db, location=location)

    head = build_head(f"/etkinlik/{event.id}", test_db)

    assert _ld(head, "event-jsonld") is None
    assert _ld(head, "breadcrumb-jsonld") is not None
    assert 'content="index, follow"' in head


def test_event_without_card_falls_back_to_banner(test_db):
    event = _event(test_db, thumbnail_url=None)

    head = build_head(f"/etkinlik/{event.id}", test_db)

    assert 'og:image" content="https://eventradar.dev/banner.png"' in head
    assert "image" not in _ld(head, "event-jsonld")


@pytest.mark.parametrize(
    "over", [dict(is_active=False), dict(date=datetime.now() - timedelta(days=1))]
)
def test_inactive_or_past_event_is_noindex(test_db, over):
    event = _event(test_db, **over)

    head = build_head(f"/etkinlik/{event.id}", test_db)

    assert 'content="noindex, follow"' in head
    assert event.title not in head


def test_missing_event_is_noindex(test_db):
    assert 'content="noindex, follow"' in build_head("/etkinlik/999999", test_db)


def test_hostile_text_cannot_break_out_of_tags_or_inject_ssi(test_db):
    evil = '</title><script>alert(1)</script><!--# include virtual="/x" --> "q"'
    event = _event(test_db, title=evil, description=evil, location=evil)

    head = build_head(f"/etkinlik/{event.id}", test_db)

    assert "<script>alert" not in head
    assert "</title><script" not in head
    assert "<!--#" not in head
    schema = _ld(head, "event-jsonld")  # still valid JSON after escaping
    assert schema["name"] == evil


def test_blog_post_head_only_for_published_posts(test_db):
    for slug, published in (("hafta-1", True), ("taslak", False)):
        test_db.add(
            BlogPost(
                slug=slug,
                title=f"Yazı {slug}",
                summary="Özet metni",
                content="x",
                week_start=datetime(2026, 1, 5 if published else 12).date(),
                week_end=datetime(2026, 1, 11 if published else 18).date(),
                is_published=published,
            )
        )
    test_db.commit()

    live = build_head("/blog/hafta-1", test_db)
    draft = build_head("/blog/taslak", test_db)

    assert "<title>Yazı hafta-1 | TechEventRadar</title>" in live
    assert 'href="https://eventradar.dev/blog/hafta-1"' in live
    blog_ld = _ld(live, "blog-jsonld")
    assert blog_ld is not None
    assert blog_ld["@type"] == "BlogPosting"
    assert blog_ld["headline"] == "Yazı hafta-1"
    assert blog_ld["mainEntityOfPage"] == "https://eventradar.dev/blog/hafta-1"
    assert 'content="noindex, follow"' in draft


def test_blog_body_renders_published_post_and_index_fallback(test_db):
    test_db.add_all(
        [
            BlogPost(
                slug="hafta-1",
                title="Haftalık <script>bad</script> Özet",
                summary="Kısa özet",
                content="Etkinlik listesi içeriği",
                week_start=datetime(2026, 12, 14).date(),
                week_end=datetime(2026, 12, 20).date(),
                is_published=True,
            ),
            BlogPost(
                slug="taslak-1",
                title="Taslak Yazı",
                summary="Görünmemeli",
                content="Gizli",
                week_start=datetime(2026, 12, 21).date(),
                week_end=datetime(2026, 12, 27).date(),
                is_published=False,
            ),
        ]
    )
    test_db.commit()

    detail = build_home_body("/blog/hafta-1", test_db)
    assert detail.startswith("<div data-ssr-fallback>")
    assert "&lt;script&gt;bad&lt;/script&gt;" in detail
    assert "<script>bad" not in detail
    assert "Etkinlik listesi içeriği" in detail
    assert build_home_body("/blog/taslak-1", test_db) == ""
    assert build_home_body("/blog/yok", test_db) == ""

    index = build_home_body("/blog", test_db)
    assert 'href="/blog/hafta-1"' in index
    assert "taslak-1" not in index


def test_endpoint_returns_html_fragment(test_db):
    app = FastAPI()
    app.include_router(public.router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: test_db
    with TestClient(app) as client:
        response = client.get("/api/seo/head/hackathonlar")
        root = client.get("/api/seo/head/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Hackathon Etkinlikleri" in response.text
    assert f"<title>{html.escape(DEFAULT_TITLE)}</title>" in root.text


def test_home_body_lists_upcoming_events_and_escapes_text(test_db):
    _event(
        test_db,
        title="<script>x</script> Zirve",
        location="Ankara",
        url="https://x.dev/1",
    )
    _event(
        test_db,
        title="Geçmiş",
        url="https://x.dev/2",
        date=datetime.now() - timedelta(days=30),
    )
    _event(test_db, title="Gizli", url="https://x.dev/3", is_active=False)

    body = build_home_body("/", test_db)

    assert body.startswith("<div data-ssr-fallback>")
    assert "&lt;script&gt;x&lt;/script&gt; Zirve" in body
    assert "<script>x" not in body
    assert "Ankara" in body and 'href="/events/' in body
    assert "Geçmiş" not in body and "Gizli" not in body


def test_home_body_is_limited_and_ordered_by_date(test_db):
    for i in range(25):
        _event(
            test_db,
            title=f"E{i:02d}",
            url=f"https://x.dev/e{i}",
            date=FUTURE + timedelta(days=i),
        )

    body = build_home_body("/", test_db)

    assert body.count("<li>") == 20
    assert body.index("E00") < body.index("E19") and "E20" not in body


@pytest.mark.parametrize("path", ["/kategoriler", "/events/x", "/yok"])
def test_home_body_is_empty_for_other_paths(test_db, path):
    _event(test_db)

    assert build_home_body(path, test_db) == ""


def test_home_body_is_empty_without_upcoming_events(test_db):
    assert build_home_body("/", test_db) == ""


def test_body_endpoint_serves_fragment_only_for_home(test_db):
    _event(test_db)
    app = FastAPI()
    app.include_router(public.router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: test_db
    with TestClient(app) as client:
        home = client.get("/api/seo/body/")
        other = client.get("/api/seo/body/takvim")

    assert home.status_code == 200 and "data-ssr-fallback" in home.text
    assert other.status_code == 200 and other.text == ""


def test_page_title_keeps_suffix_when_it_fits():
    assert page_title("Hackathon 2026") == "Hackathon 2026 | TechEventRadar"


def test_page_title_drops_suffix_before_truncating():
    title = "x" * (TITLE_MAX - 5)

    assert page_title(title) == title


def test_page_title_truncates_titles_longer_than_the_limit():
    result = page_title("y" * 200)

    assert len(result) == TITLE_MAX
    assert result.endswith("…")


def test_long_event_title_stays_within_title_limit(test_db):
    event = _event(test_db, title="Uzun etkinlik adı " * 8)

    head = build_head(f"/events/{event.slug}", test_db)

    title = html.unescape(re.search(r"<title>(.*?)</title>", head).group(1))
    assert len(title) <= TITLE_MAX


def test_event_page_card_image_has_descriptive_alt(test_db):
    from app.api.discovery import event_detail

    event = _event(test_db, title="Ben & Sen <3")

    page = event_detail(event.slug, test_db).body.decode()

    assert 'alt="Ben &amp; Sen &lt;3 etkinlik kartı"' in page
    assert 'alt=""' not in page
