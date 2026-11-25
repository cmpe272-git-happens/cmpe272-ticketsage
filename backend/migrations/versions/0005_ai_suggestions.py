"""add ai_suggestions table

Mirrors app.models.ai.AISuggestionRecord: one row per AI run on a ticket (classification,
RAG answer with its sources, and the agent's decision).
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005_ai_suggestions"
down_revision = "0004_kb_tables"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "ai_suggestions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "ticket_id",
            sa.Integer(),
            sa.ForeignKey("tickets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("status_reason", sa.String(30), nullable=True),
        sa.Column("category", sa.String(30), nullable=True),
        sa.Column("priority", sa.String(20), nullable=True),
        sa.Column(
            "support_group_id", sa.Integer(), sa.ForeignKey("support_groups.id"), nullable=True
        ),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("sources", JSONB(), server_default="[]", nullable=False),
        sa.Column("model", sa.String(100), nullable=True),
        sa.Column("prompt_version", sa.String(100), nullable=True),
        sa.Column("input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("latency_ms", sa.Float(), server_default="0", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("decision", sa.String(20), nullable=True),
        sa.Column("decided_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'ready', 'needs_review', 'failed')",
            name="ck_ai_suggestions_status",
        ),
        sa.CheckConstraint(
            "decision IS NULL OR decision IN ('accepted', 'overridden')",
            name="ck_ai_suggestions_decision",
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_ai_suggestions_confidence",
        ),
    )
    op.create_index(
        "ix_ai_suggestions_ticket_latest", "ai_suggestions", ["ticket_id", "created_at"]
    )


def downgrade():
    op.drop_table("ai_suggestions")
