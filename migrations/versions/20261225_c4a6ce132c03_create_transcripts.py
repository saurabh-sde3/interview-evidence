"""create transcripts

Revision ID: c4a6ce132c03
Revises: 56e68b59a51f
"""

import sqlalchemy as sa
from alembic import op

revision = "c4a6ce132c03"
down_revision = "56e68b59a51f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "transcripts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("source_format", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_format IN ('text', 'vtt', 'srt', 'notes')",
            name=op.f("ck_transcripts_source_format"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transcripts")),
    )
    op.create_table(
        "transcript_turns",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("transcript_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("speaker", sa.String(length=100), nullable=True),
        sa.Column("start_ms", sa.Integer(), nullable=True),
        sa.Column("end_ms", sa.Integer(), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "end_ms IS NULL OR (start_ms IS NOT NULL AND end_ms >= start_ms)",
            name=op.f("ck_transcript_turns_end_after_start"),
        ),
        sa.CheckConstraint("start_ms >= 0", name=op.f("ck_transcript_turns_start_not_negative")),
        sa.ForeignKeyConstraint(
            ["transcript_id"],
            ["transcripts.id"],
            name=op.f("fk_transcript_turns_transcript_id_transcripts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transcript_turns")),
        sa.UniqueConstraint("transcript_id", "position", name="uq_transcript_turns_position"),
    )


def downgrade() -> None:
    op.drop_table("transcript_turns")
    op.drop_table("transcripts")
