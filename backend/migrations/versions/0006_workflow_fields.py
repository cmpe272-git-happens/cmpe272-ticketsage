"""add workflow tracking to tickets"""
from alembic import op
import sqlalchemy as sa

revision = "0006_workflow_fields"
down_revision = "0005_ai_suggestions"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tickets", sa.Column("workflow_status", sa.String(30), nullable=False, server_default="not_required"))
    op.add_column("tickets", sa.Column("workflow_instance_id", sa.String(100), nullable=True))
    op.add_column("tickets", sa.Column("workflow_started_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.drop_column("tickets", "workflow_instance_id")
    op.drop_column("tickets", "workflow_started_at")
    op.drop_column("tickets", "workflow_status")
