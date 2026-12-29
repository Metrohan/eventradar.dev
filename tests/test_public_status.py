from datetime import datetime

from app.models.event import Event
from app.models.scraper_log import ScraperLog
from app.models.traffic_log import TrafficLog


def test_public_status_empty_db(client):
    resp = client.get("/api/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "unknown"
    assert data["events"]["total"] == 0
    assert data["events"]["active"] == 0
    assert data["events"]["canonical_duplicates_merged"] == 0
    assert data["scraper_summary"]["overall_success_rate_percent"] is None
    assert isinstance(data["scrapers"], list)
    assert data["usage"]["anonymized"] is True


def test_public_status_metrics_and_no_error_leak(client, test_db):
    canonical = Event(
        title="Istanbul AI Hackathon",
        source="Kodluyoruz",
        url="https://example.com/events/ai-hack-1",
        location="İstanbul",
        description="Hackathon",
        is_active=True,
    )
    test_db.add(canonical)
    test_db.flush()

    duplicate = Event(
        title="Istanbul AI Hackathon (Mirror)",
        source="Anbean",
        url="https://example.com/events/ai-hack-2",
        location="İstanbul",
        description="Hackathon",
        is_active=False,
        canonical_event_id=canonical.id,
    )
    test_db.add(duplicate)

    test_db.add_all(
        [
            ScraperLog(
                source="Kodluyoruz",
                status="success",
                events_found=10,
                new_events=2,
                updated_events=8,
                duration_seconds=4.0,
            ),
            ScraperLog(
                source="Anbean",
                status="success",
                events_found=10,
                new_events=3,
                updated_events=7,
                duration_seconds=6.0,
            ),
            ScraperLog(
                source="TechCareer",
                status="success",
                events_found=20,
                new_events=5,
                updated_events=15,
                duration_seconds=8.0,
            ),
            ScraperLog(
                source="Youthall",
                status="failed",
                events_found=0,
                new_events=0,
                updated_events=0,
                duration_seconds=2.0,
                error_message="SECRET_INTERNAL_STACKTRACE",
            ),
        ]
    )
    test_db.add(
        TrafficLog(
            path="/",
            method="GET",
            ip_address="192.0.2.0",
            user_agent="pytest",
            timestamp=datetime.now(),
        )
    )
    test_db.commit()

    resp = client.get("/api/status")
    assert resp.status_code == 200
    assert "SECRET_INTERNAL_STACKTRACE" not in resp.text

    data = resp.json()
    assert data["status"] == "degraded"  # 3/4 = 75% < 80%
    assert data["events"]["total"] == 2
    assert data["events"]["active"] == 1
    assert data["events"]["canonical_duplicates_merged"] == 1
    assert data["events"]["canonical_duplicate_rate_percent"] == 50.0

    assert data["deduplication"]["recent_fetched"] == 40
    assert data["deduplication"]["recent_new"] == 10
    assert data["deduplication"]["recent_deduplicated_updates"] == 30
    assert data["deduplication"]["duplicate_update_rate_percent"] == 75.0

    assert data["scraper_summary"]["overall_success_rate_percent"] == 75.0
    assert data["scraper_summary"]["avg_duration_seconds"] == 5.0
    for src in data["scraper_summary"]["sources"]:
        assert "last_error" not in src
    assert isinstance(data["scrapers"], list)

    assert data["usage"]["requests_today"] >= 1
    assert data["usage"]["requests_30d"] >= 1
    assert data["usage"]["anonymized"] is True

    html_resp = client.get("/status")
    assert html_resp.status_code == 200
    assert "text/html" in html_resp.headers["content-type"]
    assert "Sistem Durumu" in html_resp.text
    assert "/api/status" in html_resp.text
    assert "Kodluyoruz" in html_resp.text
    assert "SECRET_INTERNAL_STACKTRACE" not in html_resp.text


def test_nginx_proxies_status_route_to_backend():
    import re
    from pathlib import Path

    nginx_conf = (
        Path(__file__).resolve().parents[1] / "frontend/nginx.conf"
    ).read_text()
    match = re.search(
        r"location\s+~\s+(\S+)\s*\{[^}]*proxy_pass\s+http://backend:8000;", nginx_conf
    )
    assert match is not None
    pattern = re.compile(match.group(1))
    assert pattern.search("/status") is not None
    assert pattern.search("/status-other") is None
