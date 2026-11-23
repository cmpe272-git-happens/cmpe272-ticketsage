"""add knowledge-base tables

Mirrors app.models.kb: kb_documents and kb_chunks (384-dim pgvector embeddings with an
HNSW cosine index).

The KB tables only hold an index of the files in kb/, rebuilt by `python -m app.kb.ingest`.
A database set up before this migration may already have them, created by the old
`--create-tables` option and possibly missing newer columns, so any existing copies are
dropped and recreated. Run the ingest command after upgrading.
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision = "0004_kb_tables"
down_revision = "0003_sla_flags"
branch_labels = None
depends_on = None

# all-MiniLM-L6-v2 output size; must match app.models.kb.EMBEDDING_DIM.
EMBEDDING_DIM = 384


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("DROP TABLE IF EXISTS kb_chunks")
    op.execute("DROP TABLE IF EXISTS kb_documents")

    op.create_table(
        "kb_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("doc_key", sa.String(32), nullable=False, unique=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("audience", sa.String(16), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("support_group", sa.String(50), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "source_type IN ('guide', 'policy', 'resolved_ticket')",
            name="ck_kb_documents_source_type",
        ),
        sa.CheckConstraint("audience IN ('everyone', 'agents')", name="ck_kb_documents_audience"),
    )

    op.create_table(
        "kb_chunks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Integer(),
            sa.ForeignKey("kb_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("heading", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_DIM), nullable=False),
        sa.Column("embedding_model", sa.String(200), nullable=False),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_kb_chunks_document_chunk"),
    )
    op.create_index("ix_kb_chunks_document_id", "kb_chunks", ["document_id"])
    op.create_index(
        "ix_kb_chunks_embedding_hnsw",
        "kb_chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_with={"m": 16, "ef_construction": 64},
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade():
    op.drop_index("ix_kb_chunks_embedding_hnsw", table_name="kb_chunks")
    op.drop_index("ix_kb_chunks_document_id", table_name="kb_chunks")
    op.drop_table("kb_chunks")
    op.drop_table("kb_documents")
