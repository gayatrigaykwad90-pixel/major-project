from pydantic import BaseModel


class LearningStep(BaseModel):
    skill_id: int
    skill_name: str
    proficiency: float
    target_proficiency: float
    importance: float = 1.0
    priority: float
    bucket: str


class LearningPathResponse(BaseModel):
    steps: list[LearningStep]
