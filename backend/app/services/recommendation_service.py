"""Recommend catalogued learning resources that cover career skill gaps."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.recommendation import rank
from app.models.learning_resource import LearningResource, ResourceSkill
from app.services.gap_analysis_service import gap_analysis
from app.services.profile_service import get_profile


def recommendations(db: Session, user_id: int, *, limit: int = 10) -> list[dict]:
    profile = get_profile(db, user_id)
    if profile.target_career_id is None:
        return []
    gaps = gap_analysis(db, profile.id, profile.target_career_id)
    rows = db.execute(select(LearningResource, ResourceSkill.skill_id)
                      .join(ResourceSkill, ResourceSkill.resource_id == LearningResource.id)
                      .order_by(LearningResource.id)).all()
    resources_by_id: dict[int, dict] = {}
    for resource, skill_id in rows:
        item = resources_by_id.setdefault(resource.id, {
            "id": resource.id, "title": resource.title, "url": resource.url,
            "resource_type": resource.resource_type, "description": resource.description, "skill_ids": []})
        item["skill_ids"].append(skill_id)
    return rank(gaps, list(resources_by_id.values()), limit=limit)
