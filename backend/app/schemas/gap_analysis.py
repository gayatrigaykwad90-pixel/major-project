from pydantic import BaseModel


class GapAnalysisRequest(BaseModel):
    career_id: int
class GapItem(BaseModel):
    skill_id: int
    skill_name: str
    proficiency: float
    target_proficiency: float
    bucket: str
