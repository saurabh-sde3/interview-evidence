from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


def _text(max_length: int):
    return Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)
    ]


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

    title: _text(200)
    skills: list[RubricSkillCreate] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def reject_duplicate_skills(self) -> Self:
        names = [skill.name.lower() for skill in self.skills]
        if len(set(names)) != len(names):
            raise ValueError("skill names must be unique within a rubric")
        return self
