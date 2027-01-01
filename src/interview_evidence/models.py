import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from interview_evidence.db import Base
from interview_evidence.embeddings import EMBEDDING_DIMENSIONS
from interview_evidence.schemas import SkillStatus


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


class Transcript(Base):
    __tablename__ = "transcripts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200))
    source_format: Mapped[str] = mapped_column(String(20))
    # The speaker label of the candidate, chosen by a person. Empty until someone marks it.
    candidate_speaker: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    turns: Mapped[list["TranscriptTurn"]] = relationship(
        back_populates="transcript",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="TranscriptTurn.position",
    )

    __table_args__ = (
        CheckConstraint("source_format IN ('text', 'vtt', 'srt', 'notes')", name="source_format"),
    )


class TranscriptTurn(Base):
    """One uninterrupted piece of speech. Quotes point to a turn and a place in its text."""

    __tablename__ = "transcript_turns"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcripts.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    # Empty when the source does not say who spoke or when. We never guess either.
    speaker: Mapped[str | None] = mapped_column(String(100))
    start_ms: Mapped[int | None]
    end_ms: Mapped[int | None]
    text: Mapped[str] = mapped_column(Text)

    transcript: Mapped[Transcript] = relationship(back_populates="turns")

    __table_args__ = (
        UniqueConstraint("transcript_id", "position", name="uq_transcript_turns_position"),
        CheckConstraint("start_ms >= 0", name="start_not_negative"),
        CheckConstraint(
            "end_ms IS NULL OR (start_ms IS NOT NULL AND end_ms >= start_ms)",
            name="end_after_start",
        ),
    )


class TranscriptChunk(Base):
    """A searchable piece of one candidate turn.

    It stores only where the text is, not a copy of it, so it can never differ from the transcript.
    """

    __tablename__ = "transcript_chunks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    turn_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcript_turns.id", ondelete="CASCADE")
    )
    start_char: Mapped[int]
    end_char: Mapped[int]
    embedding_model: Mapped[str] = mapped_column(String(100))
    # No vector index: a search only looks at one transcript, so comparing every chunk is fast
    # and, unlike an approximate index, never misses a match.
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))

    turn: Mapped[TranscriptTurn] = relationship()

    __table_args__ = (
        UniqueConstraint("turn_id", "start_char"),
        CheckConstraint("start_char >= 0 AND end_char > start_char", name="valid_range"),
    )

    @property
    def text(self) -> str:
        return self.turn.text[self.start_char : self.end_char]


class Scorecard(Base):
    """A drafted assessment of one transcript against one rubric."""

    __tablename__ = "scorecards"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcripts.id", ondelete="CASCADE"), index=True
    )
    # RESTRICT, because scores mean nothing without the rubric levels they refer to.
    rubric_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rubrics.id", ondelete="RESTRICT"))
    # The models that made the draft, so results of different models can be compared later.
    llm_model: Mapped[str] = mapped_column(String(100))
    embedding_model: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Set when a person has approved the whole scorecard. After that it cannot change.
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    transcript: Mapped[Transcript] = relationship()
    rubric: Mapped[Rubric] = relationship()
    skills: Mapped[list["ScorecardSkill"]] = relationship(
        back_populates="scorecard",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ScorecardSkill.position",
    )


class ScorecardSkill(Base):
    __tablename__ = "scorecard_skills"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    scorecard_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("scorecards.id", ondelete="CASCADE"))
    rubric_skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rubric_skills.id", ondelete="RESTRICT")
    )
    position: Mapped[int]
    # Empty when there is no evidence, or not enough to choose a level.
    draft_score: Mapped[int | None]
    # How many quotes the model proposed that are not in the transcript.
    rejected_quotes: Mapped[int]
    # The person's decision. Kept next to the draft, so it stays visible what was changed.
    final_score: Mapped[int | None]
    note: Mapped[str | None] = mapped_column(Text)
    # Needed because an empty final score can be a decision too: "we cannot rate this".
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    scorecard: Mapped[Scorecard] = relationship(back_populates="skills")
    rubric_skill: Mapped[RubricSkill] = relationship()
    quotes: Mapped[list["ScorecardQuote"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ScorecardQuote.position",
    )

    __table_args__ = (
        UniqueConstraint("scorecard_id", "rubric_skill_id"),
        CheckConstraint("rejected_quotes >= 0", name="rejected_not_negative"),
        CheckConstraint(
            "reviewed_at IS NOT NULL OR (final_score IS NULL AND note IS NULL)",
            name="decision_has_review",
        ),
    )

    @property
    def draft_status(self) -> SkillStatus:
        return SkillStatus.of(self.draft_score, bool(self.quotes))


class ScorecardQuote(Base):
    """A verified quote. Like a chunk, it stores where the text is and not a copy of it."""

    __tablename__ = "scorecard_quotes"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    scorecard_skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("scorecard_skills.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    turn_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcript_turns.id", ondelete="CASCADE"), index=True
    )
    start_char: Mapped[int]
    end_char: Mapped[int]
    # False for a quote about the skill that the draft score is not based on.
    supports_score: Mapped[bool]

    turn: Mapped[TranscriptTurn] = relationship()

    __table_args__ = (
        UniqueConstraint("scorecard_skill_id", "position"),
        CheckConstraint("start_char >= 0 AND end_char > start_char", name="valid_range"),
    )

    @property
    def text(self) -> str:
        return self.turn.text[self.start_char : self.end_char]
