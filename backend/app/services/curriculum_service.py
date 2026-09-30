"""Compare curriculum coverage with a student's target career requirements."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.curriculum import CurriculumSkill, CurriculumSubject
from app.models.skill import Skill
from app.models.student import StudentProfile
from app.services.career_service import requirements
from app.services.profile_service import get_profile


def curriculum_gaps(db: Session, user_id: int) -> list[dict]:
    profile = get_profile(db, user_id)
    if profile.target_career_id is None:
        return []
    subject_query = select(CurriculumSubject.id).where(CurriculumSubject.university.is_(None))
    if profile.university:
        subject_query = select(CurriculumSubject.id).where(
            (CurriculumSubject.university == profile.university) | (CurriculumSubject.university.is_(None))
        )
    covered_ids = set(db.scalars(select(CurriculumSkill.skill_id).where(
        CurriculumSkill.subject_id.in_(subject_query))).all())
    gaps = [row for row in requirements(db, profile.target_career_id) if row["skill_id"] not in covered_ids]
    for row in gaps:
        row["reason"] = "not covered by a matching curriculum subject"
    return gaps
