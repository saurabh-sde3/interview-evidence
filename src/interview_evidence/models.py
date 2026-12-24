import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from interview_evidence.db import Base


class Rubric(Base):
    __tablename__ = "rubrics"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    skills: Mapped[list["RubricSkill"]] = relationship(
        back_populates="rubric",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="RubricSkill.position",
    )


class RubricSkill(Base):
    __tablename__ = "rubric_skills"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    rubric_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rubrics.id", ondelete="CASCADE"))
    position: Mapped[int]
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    # Levels are always read and saved together with their skill, so they don't need a table.
    levels: Mapped[list[dict]] = mapped_column(JSONB)

    rubric: Mapped[Rubric] = relationship(back_populates="skills")

    __table_args__ = (
        Index("uq_rubric_skills_rubric_id_name", "rubric_id", func.lower(name), unique=True),
    )
