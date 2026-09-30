from pydantic import BaseModel, Field, field_validator


class WhatIfRequest(BaseModel):
    improvements: dict[int, float] = Field(default_factory=dict)

    @field_validator("improvements")
    @classmethod
    def validate_improvements(cls, values: dict[int, float]) -> dict[int, float]:
        if any(skill_id <= 0 for skill_id in values):
            raise ValueError("skill IDs must be positive")
        if any(not 0 <= value <= 1 for value in values.values()):
            raise ValueError("proficiency values must be between 0 and 1")
        return values


class WhatIfResponse(BaseModel):
    current_score: float
    simulated_score: float
    delta: float
    gaps: list[dict]
