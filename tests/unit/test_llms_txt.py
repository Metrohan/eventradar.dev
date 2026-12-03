import os
from datetime import datetime, timedelta, timezone

from app.models.event import Event
from app.services.llms_service import build_llms_full

os.environ.setdefault("ADMIN_PASSWORD", "testpassword")


def _event(title, date, source="kaynak", location=None, **kw):
    kw.setdefault("url", f"https://example.com/{title.replace(' ', '-')}")
    return Event(title=title, date=date, source=source, location=location, **kw)


def test_llms_txt_is_plain_text_markdown_with_title_and_summary(client):
    resp = client.get("/llms.txt")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/plain")
    lines = resp.text.splitlines()
    assert lines[0] == "# TechEventRadar"
    assert any(line.startswith("> ") for line in lines)
    assert "https://eventradar.dev/sitemap.xml" in resp.text
    assert "https://eventradar.dev/llms-full.txt" in resp.text


def test_llms_txt_does_not_point_at_admin_paths(client):
    assert "/admin" not in client.get("/llms.txt").text


def test_llms_full_lists_upcoming_events_soonest_first_undated_last(test_db, client):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    test_db.add_all(
        [
            _event("Sonra Etkinlik", now + timedelta(days=9), location="Ankara"),
            _event("Once Etkinlik", now + timedelta(days=2), location="Online"),
            _event("Tarihsiz Etkinlik", None),
            _event("Gecmis Etkinlik", now - timedelta(days=30)),
        ]
    )
    test_db.commit()
    body = client.get("/llms-full.txt").text
    assert "Gecmis Etkinlik" not in body
    order = [
        body.index(t) for t in ("Once Etkinlik", "Sonra Etkinlik", "Tarihsiz Etkinlik")
    ]
    assert order == sorted(order)
    assert "## Upcoming events" in body


def test_llms_full_says_so_when_there_are_no_events(client):
    assert "No upcoming events right now." in client.get("/llms-full.txt").text


def test_llms_full_publishes_facts_only_and_keeps_links_intact():
    event = _event(
        "Python [Workshop]\nbolum 2",
        datetime(2026, 12, 3, 18, 30),
        source="Komunite",
        location="Istanbul",
        description="SECRET-SOURCE-DESCRIPTION",
        image_url="https://example.com/x.png",
        url="https://example.com/organiser",
        attendance="hybrid",
        slug="python-workshop",
    )
    body = build_llms_full([event])
    assert "SECRET-SOURCE-DESCRIPTION" not in body
    assert "example.com" not in body
    line = next(line for line in body.splitlines() if "Python" in line)
    assert line.startswith("- [Python (Workshop) bolum 2](https://eventradar.dev/")
    assert (
        "2026-12-03 18:30" in line and "hybrid" in line and "source: Komunite" in line
    )


def test_llms_full_is_capped():
    now = datetime(2026, 12, 1)
    events = [
        _event(f"E{i}", now + timedelta(days=i), slug=f"e{i}") for i in range(300)
    ]
    body = build_llms_full(events)
    assert body.count("\n- [E") == 200
