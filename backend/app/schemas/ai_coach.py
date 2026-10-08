from pydantic import BaseModel, ConfigDict, Field, field_validator


class CoachRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=1200)

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message must not be blank")
        return value


class CoachLearnFirst(BaseModel):
    skill: str
    rank: int
    priority: float
    proficiency: float
    target_proficiency: float
    bucket: str
    reason: str
    prerequisites: list[str] = Field(default_factory=list)


class CoachResponse(BaseModel):
    answer: str
    learn_first: CoachLearnFirst | None
    referenced_skills: list[str]
    suggested_actions: list[str]
