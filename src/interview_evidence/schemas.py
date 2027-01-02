from enum import StrEnum
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


def _reject_null_character(value: str) -> str:
    # Valid in JSON, but Postgres cannot store it and would fail with a server error.
    if "\0" in value:
        raise ValueError("text cannot contain a null character")
    return value


def _text(max_length: int):
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length),
        AfterValidator(_reject_null_character),
    ]


Title = _text(200)
# May be blank, because an empty text box means there is no note.
ReviewNote = Annotated[
    str, StringConstraints(max_length=2000), AfterValidator(_reject_null_character)
]
MAX_TURNS = 20_000


class RubricLevel(BaseModel):
    """What a given score looks like for one skill."""

    model_config = ConfigDict(extra="forbid")

    score: int = Field(ge=1, le=10)
    description: _text(1000)


class RubricSkillCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: _text(100)
    description: _text(2000)
    levels: list[RubricLevel] = Field(min_length=2, max_length=10)

    @model_validator(mode="after")
    def order_levels(self) -> Self:
        scores = [level.score for level in self.levels]
        if len(set(scores)) != len(scores):
            raise ValueError("each level needs a different score")
        self.levels.sort(key=lambda level: level.score)
        return self


class RubricCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    skills: list[RubricSkillCreate] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def reject_duplicate_skills(self) -> Self:
        names = [skill.name.lower() for skill in self.skills]
        if len(set(names)) != len(names):
            raise ValueError("skill names must be unique within a rubric")
        return self


class TranscriptFormat(StrEnum):
    TEXT = "text"
    VTT = "vtt"
    SRT = "srt"
    NOTES = "notes"


class SkillStatus(StrEnum):
    RATED = "rated"
    # The skill came up, but the quotes do not say enough to choose a level.
    UNCLEAR = "unclear"
    NOT_COVERED = "not_covered"

    @classmethod
    def of(cls, score: int | None, has_quotes: bool) -> Self:
        """Always worked out and never stored, so it cannot disagree with the evidence."""
        if score is not None:
            return cls.RATED
        return cls.UNCLEAR if has_quotes else cls.NOT_COVERED


class TurnCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    speaker: _text(100) | None = None
    # Milliseconds from the start of the recording. The limit is the Postgres integer maximum.
    start_ms: int | None = Field(default=None, ge=0, le=2**31 - 1)
    end_ms: int | None = Field(default=None, ge=0, le=2**31 - 1)
    text: _text(100_000)

    @model_validator(mode="after")
    def check_times(self) -> Self:
        if self.end_ms is not None and (self.start_ms is None or self.end_ms < self.start_ms):
            raise ValueError("a turn cannot end before it starts")
        return self


class TranscriptCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    source_format: TranscriptFormat
    turns: list[TurnCreate] = Field(min_length=1, max_length=MAX_TURNS)
