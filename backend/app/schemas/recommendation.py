from pydantic import BaseModel


class RecommendationItem(BaseModel):
    id: int
    title: str
    url: str | None = None
    resource_type: str | None = None
    description: str | None = None
    skill_ids: list[int]
    relevance: float


class RecommendationResponse(BaseModel):
    recommendations: list[RecommendationItem]
