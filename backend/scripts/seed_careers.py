"""Idempotently seed five careers and their weighted skill requirements."""
from app.database import SessionLocal
from app.models.career import CareerRole, CareerSkill
from app.models.skill import Skill
from scripts._seed import get_or_create

CAREERS = {
    "Backend Engineer": {"Python": 0.9, "FastAPI": 0.8, "PostgreSQL": 0.8, "REST APIs": 0.8, "Docker": 0.6, "System Design": 0.7},
    "Frontend Engineer": {"JavaScript": 0.9, "TypeScript": 0.8, "React": 0.9, "HTML": 0.8, "CSS": 0.8, "Testing": 0.6},
    "Data Analyst": {"SQL": 0.9, "Pandas": 0.8, "Statistics": 0.8, "Data Visualization": 0.8, "ETL": 0.6},
    "Machine Learning Engineer": {"Python": 0.9, "Machine Learning": 0.9, "Scikit-learn": 0.7, "Deep Learning": 0.6, "MLOps": 0.7, "Docker": 0.6},
    "DevOps Engineer": {"Linux": 0.9, "Docker": 0.9, "Kubernetes": 0.8, "AWS": 0.8, "CI/CD": 0.8, "Terraform": 0.7},
}

def seed_careers() -> int:
    with SessionLocal() as db:
        for name, requirements in CAREERS.items():
            career = get_or_create(db, CareerRole, name=name, defaults={"description": f"Starter {name} profile"})
            for skill_name, importance in requirements.items():
                skill = db.query(Skill).filter_by(name=skill_name).one()
                get_or_create(db, CareerSkill, career_id=career.id, skill_id=skill.id,
                              defaults={"importance": importance, "target_proficiency": importance})
        db.commit()
    return len(CAREERS)

if __name__ == "__main__":
    print(f"Seeded {seed_careers()} careers.")
