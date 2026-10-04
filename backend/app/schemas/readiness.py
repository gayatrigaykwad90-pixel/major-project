from typing import Literal

from pydantic import BaseModel, Field


class ReadinessResponse(BaseModel):
    score: float
    status: Literal["not_enough_evidence", "ready", "developing", "early_stage"]
    gaps: list[dict] = Field(default_factory=list)
