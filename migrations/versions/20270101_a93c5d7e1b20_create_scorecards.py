"""create scorecards

Revision ID: a93c5d7e1b20
Revises: e2b85c3f4a17
"""

import sqlalchemy as sa
from alembic import op

revision = "a93c5d7e1b20"
down_revision = "e2b85c3f4a17"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scorecards",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("transcript_id", sa.Uuid(), nullable=False),
        sa.Column("rubric_id", sa.Uuid(), nullable=False),
        sa.Column("llm_model", sa.String(length=100), nullable=False),
        sa.Column("embedding_model", sa.String(length=100), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["rubric_id"],
            ["rubrics.id"],
            name=op.f("fk_scorecards_rubric_id_rubrics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transcript_id"],
            ["transcripts.id"],
            name=op.f("fk_scorecards_transcript_id_transcripts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scorecards")),
    )
    op.create_index(
        op.f("ix_scorecards_transcript_id"), "scorecards", ["transcript_id"], unique=False
    )
    op.create_table(
        "scorecard_skills",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scorecard_id", sa.Uuid(), nullable=False),
        sa.Column("rubric_skill_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("draft_score", sa.Integer(), nullable=True),
        sa.Column("rejected_quotes", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "rejected_quotes >= 0", name=op.f("ck_scorecard_skills_rejected_not_negative")
        ),
        sa.ForeignKeyConstraint(
            ["rubric_skill_id"],
            ["rubric_skills.id"],
            name=op.f("fk_scorecard_skills_rubric_skill_id_rubric_skills"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["scorecard_id"],
            ["scorecards.id"],
            name=op.f("fk_scorecard_skills_scorecard_id_scorecards"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scorecard_skills")),
        sa.UniqueConstraint(
            "scorecard_id",
            "rubric_skill_id",
            name=op.f("uq_scorecard_skills_scorecard_id_rubric_skill_id"),
        ),
    )
    op.create_table(
        "scorecard_quotes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scorecard_skill_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("turn_id", sa.Uuid(), nullable=False),
        sa.Column("start_char", sa.Integer(), nullable=False),
        sa.Column("end_char", sa.Integer(), nullable=False),
        sa.Column("supports_score", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "start_char >= 0 AND end_char > start_char",
            name=op.f("ck_scorecard_quotes_valid_range"),
        ),
        sa.ForeignKeyConstraint(
            ["scorecard_skill_id"],
            ["scorecard_skills.id"],
            name=op.f("fk_scorecard_quotes_scorecard_skill_id_scorecard_skills"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["turn_id"],
            ["transcript_turns.id"],
            name=op.f("fk_scorecard_quotes_turn_id_transcript_turns"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scorecard_quotes")),
        sa.UniqueConstraint(
            "scorecard_skill_id",
            "position",
            name=op.f("uq_scorecard_quotes_scorecard_skill_id_position"),
        ),
    )
    op.create_index(
        op.f("ix_scorecard_quotes_turn_id"), "scorecard_quotes", ["turn_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_scorecard_quotes_turn_id"), table_name="scorecard_quotes")
    op.drop_table("scorecard_quotes")
    op.drop_table("scorecard_skills")
    op.drop_index(op.f("ix_scorecards_transcript_id"), table_name="scorecards")
    op.drop_table("scorecards")
