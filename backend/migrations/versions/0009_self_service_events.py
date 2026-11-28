"""add self_service_events table

Mirrors app.models.ai.SelfServiceEvent: one row per self-service answer shown and per
"That fixed it" click, with the KB document ids only (no ticket text), for the deflection
rate on the admin dashboard (#186).
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0009_self_service_events"
down_revision = "0008_ticket_embeddings"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "self_service_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("doc_ids", JSONB(), server_default="[]", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("kind IN ('shown', 'solved')", name="ck_self_service_events_kind"),
    )
    op.create_index("ix_self_service_events_user_id", "self_service_events", ["user_id"])
    op.create_index(
        "ix_self_service_events_kind_created", "self_service_events", ["kind", "created_at"]
    )


def downgrade():
    op.drop_index("ix_self_service_events_kind_created", table_name="self_service_events")
    op.drop_index("ix_self_service_events_user_id", table_name="self_service_events")
    op.drop_table("self_service_events")
