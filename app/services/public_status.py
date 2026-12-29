"""Read-only, anonymized public operational metrics for /api/status and /status."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from ..models.event import Event
from ..models.scraper_log import ScraperLog
from ..models.traffic_log import TrafficLog
from .source_quality import SourceQuality


class PublicStatusService:
    """Aggregate public-safe scraper health, duplicate detection, and usage stats."""

    def __init__(self, db: Session):
        self._db = db

    def get_status(self, run_window: int = 20) -> dict:
        raw_metrics = SourceQuality(self._db).get_metrics(run_window=run_window)

        # Strip internal error details (`last_error`) from public payloads.
        public_sources = [
            {
                "key": m["key"],
                "source": m["source"],
                "total_events": m["total_events"],
                "active_events": m["active_events"],
                "completeness_percent": m["completeness_percent"],
                "success_rate_percent": m["success_rate_percent"],
                "consecutive_failures": m["consecutive_failures"],
                "last_status": m["last_status"],
                "last_run_at": m["last_run_at"],
            }
            for m in raw_metrics
        ]

        # Recent scraper run window across all sources for aggregate rates & dedup stats.
        recent_logs = (
            self._db.query(ScraperLog)
            .order_by(ScraperLog.created_at.desc(), ScraperLog.id.desc())
            .limit(max(1, len(public_sources)) * run_window)
            .all()
        )
        total_runs = len(recent_logs)
        successful_runs = sum(1 for log in recent_logs if log.status == "success")
        overall_success_rate = (
            round(100.0 * successful_runs / total_runs, 1) if total_runs else None
        )
        durations = [
            float(log.duration_seconds)
            for log in recent_logs
            if log.duration_seconds is not None
        ]
        avg_duration_seconds = (
            round(sum(durations) / len(durations), 2) if durations else None
        )

        recent_fetched = sum(int(log.events_found or 0) for log in recent_logs)
        recent_new = sum(int(log.new_events or 0) for log in recent_logs)
        recent_updated = sum(int(log.updated_events or 0) for log in recent_logs)
        duplicate_update_rate = (
            round(100.0 * recent_updated / recent_fetched, 1)
            if recent_fetched > 0
            else None
        )

        # Event & canonical duplicate counts.
        total_events = self._db.query(Event).count()
        canonical_duplicates = (
            self._db.query(Event).filter(Event.canonical_event_id.isnot(None)).count()
        )
        active_canonical_events = (
            self._db.query(Event)
            .filter(Event.is_active.is_(True), Event.canonical_event_id.is_(None))
            .count()
        )
        canonical_duplicate_rate = (
            round(100.0 * canonical_duplicates / total_events, 1)
            if total_events > 0
            else 0.0
        )

        # Anonymized usage aggregates (TrafficLog already masks IPs to /24 or /48).
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        thirty_days_ago = now - timedelta(days=30)
        requests_today = (
            self._db.query(TrafficLog)
            .filter(TrafficLog.timestamp >= today_start)
            .count()
        )
        requests_30d = (
            self._db.query(TrafficLog)
            .filter(TrafficLog.timestamp >= thirty_days_ago)
            .count()
        )
        requests_total = self._db.query(TrafficLog).count()

        # Overall status classification.
        with_runs = [s for s in public_sources if s["last_status"] is not None]
        if not with_runs:
            overall_status = "unknown"
        else:
            healthy = sum(1 for s in with_runs if s["last_status"] == "success")
            ratio = healthy / len(with_runs)
            overall_status = "operational" if ratio >= 0.8 else "degraded"

        return {
            "status": overall_status,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "events": {
                "total": total_events,
                "active": active_canonical_events,
                "canonical_duplicates_merged": canonical_duplicates,
                "canonical_duplicate_rate_percent": canonical_duplicate_rate,
            },
            "deduplication": {
                "run_window_per_source": run_window,
                "recent_fetched": recent_fetched,
                "recent_new": recent_new,
                "recent_deduplicated_updates": recent_updated,
                "duplicate_update_rate_percent": duplicate_update_rate,
            },
            "scrapers": {
                "sources_total": len(public_sources),
                "recent_runs_analyzed": total_runs,
                "overall_success_rate_percent": overall_success_rate,
                "avg_duration_seconds": avg_duration_seconds,
                "sources": public_sources,
            },
            "usage": {
                "requests_today": requests_today,
                "requests_30d": requests_30d,
                "requests_total": requests_total,
                "retention_days": 90,
                "anonymized": True,
            },
        }
