"""Inspect or apply cross-source event deduplication on the current database.

Usage:
    python scripts/deduplicate_events.py            # dry-run (default)
    python scripts/deduplicate_events.py --apply    # persist canonical links
"""

import argparse
import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, os.pardir))
sys.path.insert(0, project_root)

from app.core.database import SessionLocal
from app.models.event import Event
from app.services.event_dedup import deduplicate_active_events


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Commit canonical_event_id updates instead of rolling back.",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        result = deduplicate_active_events(db)
        linked = (
            db.query(Event)
            .filter(Event.is_active.is_(True), Event.canonical_event_id.is_not(None))
            .order_by(Event.canonical_event_id, Event.id)
            .all()
        )
        print(
            f"groups_merged={result.groups_merged} "
            f"duplicates_linked={result.duplicates_linked} "
            f"unlinked={result.unlinked} "
            f"total_active_duplicates={len(linked)}"
        )
        for dup in linked:
            canonical = (
                db.query(Event).filter(Event.id == dup.canonical_event_id).first()
            )
            canonical_desc = (
                f"#{canonical.id} ({canonical.source}, {canonical.date})"
                if canonical
                else f"#{dup.canonical_event_id}"
            )
            print(
                f"  dup #{dup.id} ({dup.source}, {dup.date}) '{dup.title}' "
                f"-> canonical {canonical_desc}"
            )

        if args.apply:
            db.commit()
            print("Applied.")
        else:
            db.rollback()
            print("Dry-run only (rolled back). Pass --apply to persist.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
