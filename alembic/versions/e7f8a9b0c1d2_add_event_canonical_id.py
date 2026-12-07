"""link cross-source duplicate events to a single canonical row

Revision ID: e7f8a9b0c1d2
Revises: d6e7f8a9b0c1
Create Date: 2026-12-06 00:00:00.000000

Duplicate rows stay in ``events`` so subsequent scrapes match their URL instead
of re-inserting and re-announcing them, while public listings and feeds only
show canonical rows (``canonical_event_id IS NULL``).
"""

from alembic import op
import sqlalchemy as sa

revision = "e7f8a9b0c1d2"
down_revision = "d6e7f8a9b0c1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "events",
        sa.Column(
            "canonical_event_id",
            sa.Integer(),
            sa.ForeignKey("events.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_events_canonical_event_id", "events", ["canonical_event_id"])


def downgrade() -> None:
    op.drop_index("ix_events_canonical_event_id", table_name="events")
    op.drop_column("events", "canonical_event_id")
