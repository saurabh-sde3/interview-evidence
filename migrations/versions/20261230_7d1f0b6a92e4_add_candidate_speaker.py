"""add candidate speaker to transcripts

Revision ID: 7d1f0b6a92e4
Revises: c4a6ce132c03
"""

import sqlalchemy as sa
from alembic import op

revision = "7d1f0b6a92e4"
down_revision = "c4a6ce132c03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "transcripts", sa.Column("candidate_speaker", sa.String(length=100), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("transcripts", "candidate_speaker")
