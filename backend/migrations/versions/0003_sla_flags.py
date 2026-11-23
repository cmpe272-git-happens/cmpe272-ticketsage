"""add SLA notification flags"""

from alembic import op

revision = "0003_sla_flags"
down_revision = "0002_notifications"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "ALTER TABLE tickets "
        "ADD COLUMN IF NOT EXISTS sla_warning_sent BOOLEAN NOT NULL DEFAULT FALSE"
    )
    op.execute(
        "ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_breached BOOLEAN NOT NULL DEFAULT FALSE"
    )


def downgrade():
    op.execute("ALTER TABLE tickets DROP COLUMN IF EXISTS sla_breached")
    op.execute("ALTER TABLE tickets DROP COLUMN IF EXISTS sla_warning_sent")
