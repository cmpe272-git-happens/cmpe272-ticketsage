"""add triage (response) SLA columns to tickets

triage_due_at = created + response_minutes of the AI's suggested priority (default medium),
with one warning and one breach flag, like the resolution SLA (#188).
"""

import sqlalchemy as sa
from alembic import op

revision = "0010_triage_sla"
down_revision = "0009_self_service_events"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tickets", sa.Column("triage_due_at", sa.DateTime(timezone=True)))
    op.add_column(
        "tickets",
        sa.Column("triage_warning_sent", sa.Boolean(), server_default="false", nullable=False),
    )
    op.add_column(
        "tickets",
        sa.Column("triage_breached", sa.Boolean(), server_default="false", nullable=False),
    )


def downgrade():
    op.drop_column("tickets", "triage_breached")
    op.drop_column("tickets", "triage_warning_sent")
    op.drop_column("tickets", "triage_due_at")
