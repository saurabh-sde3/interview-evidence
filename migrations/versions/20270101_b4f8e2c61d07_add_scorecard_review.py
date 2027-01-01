"""add scorecard review

Revision ID: b4f8e2c61d07
Revises: a93c5d7e1b20
"""

import sqlalchemy as sa
from alembic import op

revision = "b4f8e2c61d07"
down_revision = "a93c5d7e1b20"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("scorecard_skills", sa.Column("final_score", sa.Integer(), nullable=True))
    op.add_column("scorecard_skills", sa.Column("note", sa.Text(), nullable=True))
    op.add_column(
        "scorecard_skills", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "scorecards", sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_check_constraint(
        op.f("ck_scorecard_skills_decision_has_review"),
        "scorecard_skills",
        "reviewed_at IS NOT NULL OR (final_score IS NULL AND note IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_scorecard_skills_decision_has_review"), "scorecard_skills", type_="check"
    )
    op.drop_column("scorecards", "finalized_at")
    op.drop_column("scorecard_skills", "reviewed_at")
    op.drop_column("scorecard_skills", "note")
    op.drop_column("scorecard_skills", "final_score")
