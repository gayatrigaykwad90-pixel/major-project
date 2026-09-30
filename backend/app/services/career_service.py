"""Relational career catalogue and requirement queries."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.career import CareerRole, CareerSkill
from app.models.skill import Skill


def list_careers(db: Session, *, limit: int = 50, offset: int = 0) -> list[CareerRole]:
    if limit < 0 or offset < 0:
        raise ValueError("limit and offset must not be negative")
    return db.scalars(select(CareerRole).order_by(CareerRole.name).offset(offset).limit(min(limit, 100))).all()


def get_career(db: Session, career_id: int) -> CareerRole | None:
    return db.get(CareerRole, career_id)


def requirements(db: Session, career_id: int) -> list[dict]:
    rows = db.execute(select(CareerSkill, Skill).join(Skill, Skill.id == CareerSkill.skill_id)
                      .where(CareerSkill.career_id == career_id).order_by(Skill.name)).all()
    return [{"skill_id": link.skill_id, "skill_name": skill.name,
             "importance": link.importance, "target_proficiency": link.target_proficiency}
            for link, skill in rows]
