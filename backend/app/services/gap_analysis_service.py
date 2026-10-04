from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.skill_gap import analyze
from app.models.career import CareerSkill
from app.models.skill import Skill
from app.models.student_skill import StudentSkill


def gap_analysis(db: Session, student_id: int, career_id: int) -> list[dict]:
    required = [{"skill_id": cs.skill_id, "target_proficiency": cs.target_proficiency, "importance": cs.importance}
                for cs in db.scalars(select(CareerSkill).where(CareerSkill.career_id == career_id))]
    observed = {item.skill_id: item.proficiency for item in db.scalars(select(StudentSkill).where(StudentSkill.student_id == student_id))}
    skills = {item.id: item.name for item in db.scalars(select(Skill).where(Skill.id.in_([r["skill_id"] for r in required])))}
    return [{**item, "skill_name": skills.get(item["skill_id"], "Unknown")} for item in analyze(required, observed)]
