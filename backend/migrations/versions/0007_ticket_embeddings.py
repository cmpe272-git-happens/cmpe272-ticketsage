"""add ticket_embeddings table

Mirrors app.models.ai.TicketEmbedding: one 384-dim vector per ticket (all-MiniLM-L6-v2, the
KB's model) with an HNSW cosine index, for duplicate detection (#70).
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision = "0007_ticket_embeddings"
down_revision = "0006_workflow_fields"
branch_labels = None
depends_on = None

EMBEDDING_DIM = 384


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "ticket_embeddings",
        sa.Column(
            "ticket_id",
            sa.Integer(),
            sa.ForeignKey("tickets.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("embedding", Vector(EMBEDDING_DIM), nullable=False),
        sa.Column("embedding_model", sa.String(200), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_ticket_embeddings_hnsw",
        "ticket_embeddings",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_with={"m": 16, "ef_construction": 64},
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade():
    op.drop_index("ix_ticket_embeddings_hnsw", table_name="ticket_embeddings")
    op.drop_table("ticket_embeddings")
