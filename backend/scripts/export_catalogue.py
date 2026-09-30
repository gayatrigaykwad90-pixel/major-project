"""Export reference and student snapshots to ``data/`` for notebooks and reports.

PostgreSQL (or SQLite locally) remains the system of record; the exported JSON is
a derived snapshot. Run from ``backend/`` after seeding:

    python -m scripts.export_catalogue
"""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select

from app.database import SessionLocal
from app.models.career import CareerRole, CareerSkill
from app.models.education import AcademicRecord
from app.models.learning_resource import LearningResource, ResourceSkill
from app.models.skill import Skill, SkillPrerequisite
from app.models.student import StudentProfile
from app.models.student_skill import StudentSkill
from app.models.user import User

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _write(relative_path: str, payload: list[dict]) -> Path:
    destination = DATA_DIR / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return destination


def export_catalogue() -> dict[str, int]:
    """Write every snapshot file and return the record count per file."""
    snapshots = _collect_snapshots()
    for name, payload in snapshots.items():
        _write(name, payload)
    return {name: len(payload) for name, payload in snapshots.items()}


def _collect_snapshots() -> dict[str, list[dict]]:
    with SessionLocal() as db:
        skills = [{"id": skill.id, "name": skill.name, "category": skill.category,
                   "aliases": skill.aliases or []}
                  for skill in db.scalars(select(Skill).order_by(Skill.id))]
        careers = [{"id": career.id, "name": career.name, "description": career.description}
                   for career in db.scalars(select(CareerRole).order_by(CareerRole.id))]
        career_skills = [{"career_id": link.career_id, "skill_id": link.skill_id,
                          "importance": link.importance, "target_proficiency": link.target_proficiency}
                         for link in db.scalars(select(CareerSkill).order_by(CareerSkill.id))]
        prerequisites = [{"skill_id": edge.skill_id, "prerequisite_skill_id": edge.prerequisite_skill_id,
                          "weight": edge.weight}
                         for edge in db.scalars(select(SkillPrerequisite).order_by(SkillPrerequisite.id))]
        # Synthetic student snapshot: profile fields only, never account emails.
        students = [{"student_id": profile.id, "full_name": db.get(User, profile.user_id).full_name,
                     "university": profile.university, "degree": profile.degree,
                     "graduation_year": profile.graduation_year, "target_career_id": profile.target_career_id,
                     "skills": [{"skill_id": cached.skill_id, "proficiency": cached.proficiency,
                                 "confidence": cached.confidence, "freshness": cached.freshness,
                                 "status": cached.status}
                                for cached in db.scalars(select(StudentSkill)
                                                         .where(StudentSkill.student_id == profile.id)
                                                         .order_by(StudentSkill.skill_id))]}
                    for profile in db.scalars(select(StudentProfile).order_by(StudentProfile.id))]
        academic_records = [{"id": record.id, "education_id": record.education_id,
                             "subject": record.subject, "grade": record.grade}
                            for record in db.scalars(select(AcademicRecord).order_by(AcademicRecord.id))]
        resources = [{"id": resource.id, "title": resource.title, "url": resource.url,
                      "resource_type": resource.resource_type, "description": resource.description}
                     for resource in db.scalars(select(LearningResource).order_by(LearningResource.id))]
        resource_skills = [{"resource_id": link.resource_id, "skill_id": link.skill_id}
                           for link in db.scalars(select(ResourceSkill).order_by(ResourceSkill.id))]
    return {"processed/skills.json": skills, "processed/careers.json": careers,
            "processed/career_skills.json": career_skills,
            "processed/skill_prerequisites.json": prerequisites,
            "processed/learning_resources.json": resources,
            "processed/resource_skills.json": resource_skills,
            "synthetic/students.json": students,
            "synthetic/academic_records.json": academic_records}


if __name__ == "__main__":
    for name, records in export_catalogue().items():
        print(f"Wrote {records} records to data/{name}.")
