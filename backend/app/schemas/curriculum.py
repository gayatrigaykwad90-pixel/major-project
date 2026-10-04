from pydantic import BaseModel


class CurriculumGap(BaseModel):
    skill_id: int
    skill_name: str
    importance: float
    target_proficiency: float
    reason: str


class CurriculumGapResponse(BaseModel):
    gaps: list[CurriculumGap]
