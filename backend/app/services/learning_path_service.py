"""Produce a prerequisite-aware path from a learner's career gaps."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.learning_path import plan
from app.models.skill import Skill, SkillPrerequisite
from app.models.student_skill import StudentSkill
from app.services.gap_analysis_service import gap_analysis
from app.services.profile_service import get_profile

PREREQUISITE_TARGET = 0.7


def learning_path(db: Session, user_id: int, *, limit: int = 30) -> list[dict]:
    profile = get_profile(db, user_id)
    if profile.target_career_id is None:
        return []
    gaps = gap_analysis(db, profile.id, profile.target_career_id)
    prerequisite_rows = db.scalars(select(SkillPrerequisite).order_by(SkillPrerequisite.id)).all()
    prerequisites = [{"skill_id": row.skill_id, "prerequisite_skill_id": row.prerequisite_skill_id}
                     for row in prerequisite_rows]
    names = {row.id: row.name for row in db.scalars(select(Skill)).all()}
    observed = {row.skill_id: min(1.0, max(0.0, row.proficiency / 100.0))
                for row in db.scalars(select(StudentSkill).where(StudentSkill.student_id == profile.id))}
    by_id = {row["skill_id"]: row for row in gaps}
    required_before = [skill_id for skill_id, row in by_id.items()
                       if row["proficiency"] < row["target_proficiency"]]
    dependencies: dict[int, list[SkillPrerequisite]] = {}
    for edge in prerequisite_rows:
        dependencies.setdefault(edge.skill_id, []).append(edge)
    pending, visited = list(required_before), set()
    while pending:
        dependent = pending.pop()
        if dependent in visited:
            continue
        visited.add(dependent)
        for edge in dependencies.get(dependent, []):
            prerequisite = edge.prerequisite_skill_id
            proficiency = observed.get(prerequisite, 0.0)
            if prerequisite not in by_id and proficiency < PREREQUISITE_TARGET:
                by_id[prerequisite] = {
                    "skill_id": prerequisite,
                    "skill_name": names.get(prerequisite, f"Skill {prerequisite}"),
                    "proficiency": proficiency,
                    "target_proficiency": PREREQUISITE_TARGET,
                    "importance": max(0.0, float(edge.weight)),
                    "bucket": "missing" if proficiency == 0 else "weak",
                    "reason": "Required prerequisite",
                }
            if proficiency < PREREQUISITE_TARGET:
                pending.append(prerequisite)
    return plan(list(by_id.values()), prerequisites, limit=limit)
