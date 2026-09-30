"""Seed the small canonical prerequisite graph used by the demo dataset."""
from sqlalchemy import select

from app.database import SessionLocal
from app.models.skill import Skill, SkillPrerequisite
from scripts._seed import get_or_create


PREREQUISITES = {
    "Pandas": ["Python"],
    "NumPy": ["Python"],
    "Statistics": ["SQL"],
    "Data Visualization": ["Pandas", "Statistics"],
    "ETL": ["SQL", "Data Modeling"],
    "FastAPI": ["Python", "REST APIs"],
    "Machine Learning": ["Python", "Statistics", "NumPy"],
    "Scikit-learn": ["Python", "Machine Learning"],
}


def seed_prerequisites() -> int:
    with SessionLocal() as db:
        created = 0
        for skill_name, prerequisite_names in PREREQUISITES.items():
            skill = db.scalar(select(Skill).where(Skill.name == skill_name))
            if skill is None:
                continue
            for prerequisite_name in prerequisite_names:
                prerequisite = db.scalar(select(Skill).where(Skill.name == prerequisite_name))
                if prerequisite is None:
                    continue
                get_or_create(db, SkillPrerequisite, skill_id=skill.id,
                              prerequisite_skill_id=prerequisite.id,
                              defaults={"weight": 1.0})
                created += 1
        db.commit()
        return created


if __name__ == "__main__":
    print(f"Seeded {seed_prerequisites()} prerequisite relationships.")