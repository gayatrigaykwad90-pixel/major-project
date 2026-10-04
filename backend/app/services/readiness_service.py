"""Compute readiness from the authenticated learner's career gap data."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.readiness import score, status
from app.models.student_skill import StudentSkill
from app.services.gap_analysis_service import gap_analysis
from app.services.profile_service import get_profile


def readiness(db: Session, user_id: int) -> dict:
    profile = get_profile(db, user_id)
    if profile.target_career_id is None:
        return {"score": 0.0, "status": "not_enough_evidence", "gaps": []}
    gaps = gap_analysis(db, profile.id, profile.target_career_id)
    has_evidence = db.scalar(select(StudentSkill.id).where(StudentSkill.student_id == profile.id).limit(1)) is not None
    value = score(gaps)
    return {"score": value, "status": status(value, has_evidence=has_evidence), "gaps": gaps}
