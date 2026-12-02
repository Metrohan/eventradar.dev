from datetime import datetime, timezone

import pytest

from app.services.llms_txt_service import (
    build_llms_txt,
    build_llms_full_txt,
    SITE_URL,
    FULL_EVENT_LIMIT,
)


def _make_event(
    id_: int,
    title: str = None,
    start_date=None,
    city: str = None,
    description: str = None,
    source_name: str = None,
    registration_url: str = None,
):
    from unittest.mock import MagicMock

    e = MagicMock()
    e.id = id_
    e.slug = f"etkinlik-{id_}"
    e.source_slug = f"source-{id_}"
    e.title = title or f"Etkinlik {id_}"
    e.start_date = start_date
    e.city = city
    e.description = description
    e.source_name = source_name
    e.registration_url = registration_url
    return e


def _make_post(slug: str, title: str = None, content: str = None, created_at=None):
    from unittest.mock import MagicMock

    p = MagicMock()
    p.slug = slug
    p.title = title or f"Blog {slug}"
    p.content = content or f"Content for {slug}"
    p.is_published = True
    p.created_at = created_at
    return p


def test_llms_txt_has_header():
    txt = build_llms_txt([], [])
    assert txt.startswith("# TechEventRadar")
    assert "> Türkiye'deki güncel teknoloji etkinliklerini" in txt


def test_llms_txt_has_core_pages():
    txt = build_llms_txt([], [])
    assert "## Ana Sayfalar" in txt
    assert f"[Ana Sayfa]({SITE_URL})" in txt
    assert f"[Hackathonlar]({SITE_URL}/hackathonlar)" in txt
    assert f"[Blog]({SITE_URL}/blog)" in txt


def test_llms_txt_upcoming_events():
    future_date = datetime(2026, 12, 15).date()
    event = _make_event(1, title="Test Hackathon", start_date=future_date, city="İstanbul")
    txt = build_llms_txt([event], [])
    assert "## Yaklaşan Etkinlikler" in txt
    assert "Test Hackathon" in txt
    assert "İstanbul" in txt
    assert "15 December 2026" in txt or "15 Aralık 2026" in txt


def test_llms_txt_recent_posts():
    post = _make_post("test-post", title="Test Blog Yazısı")
    txt = build_llms_txt([], [post])
    assert "## Son Blog Yazıları" in txt
    assert "Test Blog Yazısı" in txt
    assert f"{SITE_URL}/blog/test-post" in txt


def test_llms_txt_has_resources():
    txt = build_llms_txt([], [])
    assert "## Kaynaklar" in txt
    assert f"[RSS Feed]({SITE_URL}/api/events/rss)" in txt
    assert f"[Tam İçerik]({SITE_URL}/llms-full.txt)" in txt


def test_llms_txt_empty_data():
    txt = build_llms_txt([], [])
    assert "# TechEventRadar" in txt
    assert "## Ana Sayfalar" in txt
    assert "## Yaklaşan Etkinlikler" not in txt
    assert "## Son Blog Yazıları" not in txt


def test_llms_full_txt_has_header():
    txt = build_llms_full_txt([], [])
    assert "# TechEventRadar - Tam Etkinlik Listesi" in txt


def test_llms_full_txt_event_details():
    future_date = datetime(2026, 12, 15).date()
    event = _make_event(
        1,
        title="Detaylı Hackathon",
        start_date=future_date,
        city="Ankara",
        description="Bu bir test açıklamasıdır.",
        source_name="TestSource",
        registration_url="https://example.com/register",
    )
    txt = build_llms_full_txt([event], [])
    assert "## Etkinlikler" in txt
    assert "### Detaylı Hackathon" in txt
    assert "**Tarih:**" in txt
    assert "**Konum:** Ankara" in txt
    assert "**Kaynak:** TestSource" in txt
    assert "Bu bir test açıklamasıdır." in txt
    assert "https://example.com/register" in txt


def test_llms_full_txt_blog_posts():
    post = _make_post("detayli-yazi", title="Detaylı Blog", content="Tam blog içeriği burada.")
    txt = build_llms_full_txt([], [post])
    assert "## Blog Yazıları" in txt
    assert "### Detaylı Blog" in txt
    assert "Tam blog içeriği burada." in txt


def test_llms_full_txt_empty_data():
    txt = build_llms_full_txt([], [])
    assert "# TechEventRadar - Tam Etkinlik Listesi" in txt
    assert "## Etkinlikler" not in txt
    assert "## Blog Yazıları" not in txt


def test_llms_full_txt_event_limit():
    events = [_make_event(i) for i in range(1, FULL_EVENT_LIMIT + 10)]
    txt = build_llms_full_txt(events, [])
    assert txt.count("### Etkinlik") <= FULL_EVENT_LIMIT


def test_llms_txt_special_chars():
    future_date = datetime(2026, 12, 15).date()
    event = _make_event(1, title="Test & Demo <Event>", city="İstanbul", start_date=future_date)
    txt = build_llms_txt([event], [])
    assert "Test & Demo <Event>" in txt


def test_llms_txt_long_description_truncated():
    future_date = datetime(2026, 12, 15).date()
    long_desc = "A" * 200
    event = _make_event(1, description=long_desc, start_date=future_date)
    txt = build_llms_txt([event], [])
    # Description in llms.txt is truncated to 100 chars
    assert "A" * 100 in txt
    assert "A" * 101 not in txt


def test_llms_full_txt_long_content_truncated():
    long_content = "B" * 3000
    post = _make_post("long-post", content=long_content)
    txt = build_llms_full_txt([], [post])
    assert "..." in txt
    assert len(txt) < len(long_content) * 2
