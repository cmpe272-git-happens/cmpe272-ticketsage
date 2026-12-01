"""add ai_feedback table

Mirrors app.models.ai.AIFeedbackRecord: agents' thumbs up / down on AI suggestions, one per
agent and suggestion.
"""

import sqlalchemy as sa
from alembic import op

revision = "0007_ai_feedback"
down_revision = "0006_workflow_fields"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "ai_feedback",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "suggestion_id",
            sa.Integer(),
            sa.ForeignKey("ai_suggestions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("rating", sa.String(10), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("rating IN ('up', 'down')", name="ck_ai_feedback_rating"),
        sa.UniqueConstraint("suggestion_id", "user_id", name="uq_ai_feedback_suggestion_user"),
    )
    op.create_index("ix_ai_feedback_suggestion_id", "ai_feedback", ["suggestion_id"])


def downgrade():
    op.drop_index("ix_ai_feedback_suggestion_id", table_name="ai_feedback")
    op.drop_table("ai_feedback")
