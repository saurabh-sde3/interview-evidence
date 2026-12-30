"""create transcript chunks with embeddings

Revision ID: e2b85c3f4a17
Revises: 7d1f0b6a92e4
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision = "e2b85c3f4a17"
down_revision = "7d1f0b6a92e4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "transcript_chunks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("turn_id", sa.Uuid(), nullable=False),
        sa.Column("start_char", sa.Integer(), nullable=False),
        sa.Column("end_char", sa.Integer(), nullable=False),
        sa.Column("embedding_model", sa.String(length=100), nullable=False),
        sa.Column("embedding", Vector(1024), nullable=False),
        sa.CheckConstraint(
            "start_char >= 0 AND end_char > start_char",
            name=op.f("ck_transcript_chunks_valid_range"),
        ),
        sa.ForeignKeyConstraint(
            ["turn_id"],
            ["transcript_turns.id"],
            name=op.f("fk_transcript_chunks_turn_id_transcript_turns"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transcript_chunks")),
        sa.UniqueConstraint(
            "turn_id", "start_char", name=op.f("uq_transcript_chunks_turn_id_start_char")
        ),
    )


def downgrade() -> None:
    # The extension stays, because it may have been there before this migration.
    op.drop_table("transcript_chunks")
