"""Idempotently seed eighteen careers and their weighted skill requirements."""

from app.database import SessionLocal
from app.models.career import CareerRole, CareerSkill
from app.models.skill import Skill
from scripts._seed import get_or_create

# Career name -> {canonical skill name: importance}. Importance doubles as the
# target proficiency on the 0-1 scale. Every skill key must exist in
# scripts.seed_skills.SKILLS or seeding fails on the lookup.
CAREERS = {
    "Backend Engineer": {
        "Python": 0.9,
        "FastAPI": 0.8,
        "PostgreSQL": 0.8,
        "REST APIs": 0.8,
        "Docker": 0.6,
        "System Design": 0.7,
    },
    "Frontend Engineer": {
        "JavaScript": 0.9,
        "TypeScript": 0.8,
        "React": 0.9,
        "HTML": 0.8,
        "CSS": 0.8,
        "Testing": 0.6,
    },
    "Data Analyst": {
        "SQL": 0.9,
        "Pandas": 0.8,
        "Statistics": 0.8,
        "Data Visualization": 0.8,
        "ETL": 0.6,
    },
    "Machine Learning Engineer": {
        "Python": 0.9,
        "Machine Learning": 0.9,
        "Scikit-learn": 0.7,
        "Deep Learning": 0.6,
        "MLOps": 0.7,
        "Docker": 0.6,
    },
    "DevOps Engineer": {
        "Linux": 0.9,
        "Docker": 0.9,
        "Kubernetes": 0.8,
        "AWS": 0.8,
        "CI/CD": 0.8,
        "Terraform": 0.7,
    },
    "Full-Stack Developer": {
        "JavaScript": 0.8,
        "React": 0.8,
        "Node.js": 0.8,
        "REST APIs": 0.7,
        "PostgreSQL": 0.7,
        "Git": 0.6,
    },
    "Data Engineer": {
        "SQL": 0.9,
        "Python": 0.8,
        "ETL": 0.9,
        "Data Modeling": 0.8,
        "PostgreSQL": 0.7,
        "Docker": 0.6,
    },
    "Data Scientist": {
        "Python": 0.9,
        "Statistics": 0.9,
        "Machine Learning": 0.9,
        "Pandas": 0.8,
        "Scikit-learn": 0.7,
        "SQL": 0.6,
    },
    "Cloud Engineer": {
        "AWS": 0.9,
        "Linux": 0.8,
        "Terraform": 0.8,
        "Docker": 0.7,
        "CI/CD": 0.7,
        "Kubernetes": 0.7,
    },
    "Site Reliability Engineer": {
        "Linux": 0.9,
        "Kubernetes": 0.8,
        "CI/CD": 0.8,
        "AWS": 0.7,
        "Terraform": 0.7,
        "System Design": 0.7,
    },
    "Security Analyst": {
        "Cybersecurity": 0.9,
        "Network Security": 0.8,
        "Incident Response": 0.8,
        "OWASP": 0.7,
        "Linux": 0.7,
        "Bash": 0.6,
    },
    "NLP Engineer": {
        "Python": 0.9,
        "NLP": 0.9,
        "Deep Learning": 0.8,
        "Machine Learning": 0.8,
        "PyTorch": 0.7,
        "MLOps": 0.6,
    },
    "Computer Vision Engineer": {
        "Python": 0.9,
        "Computer Vision": 0.9,
        "Deep Learning": 0.8,
        "Machine Learning": 0.8,
        "TensorFlow": 0.7,
        "PyTorch": 0.7,
    },
    "QA Automation Engineer": {
        "Testing": 0.9,
        "Python": 0.8,
        "Debugging": 0.7,
        "CI/CD": 0.7,
        "Git": 0.7,
        "Agile": 0.6,
    },
    "Database Administrator": {
        "PostgreSQL": 0.9,
        "SQL": 0.9,
        "Database Design": 0.8,
        "Linux": 0.7,
        "MySQL": 0.6,
        "Bash": 0.6,
    },
    "Solutions Architect": {
        "System Design": 0.9,
        "AWS": 0.8,
        "REST APIs": 0.7,
        "Design Patterns": 0.7,
        "PostgreSQL": 0.6,
        "Agile": 0.6,
    },
    "Analytics Engineer": {
        "SQL": 0.9,
        "ETL": 0.8,
        "Data Modeling": 0.8,
        "Pandas": 0.7,
        "Statistics": 0.7,
        "Git": 0.6,
    },
    "Business Intelligence Analyst": {
        "SQL": 0.9,
        "Data Visualization": 0.9,
        "Excel": 0.8,
        "Statistics": 0.7,
        "Pandas": 0.7,
        "ETL": 0.6,
    },
}

DESCRIPTIONS = {
    "Backend Engineer": "Server-side services, APIs, and databases.",
    "Frontend Engineer": "User interfaces and browser applications.",
    "Data Analyst": "Dashboards, reporting, and business insight.",
    "Machine Learning Engineer": "Production ML systems and model operations.",
    "DevOps Engineer": "Automation, containers, and delivery pipelines.",
    "Full-Stack Developer": "End-to-end web features across the stack.",
    "Data Engineer": "Pipelines and warehouses that move data at scale.",
    "Data Scientist": "Statistical modelling and predictive analysis.",
    "Cloud Engineer": "Cloud infrastructure, cost, and reliability.",
    "Site Reliability Engineer": "Reliability, observability, and incident handling.",
    "Security Analyst": "Threat detection, response, and hardening.",
    "NLP Engineer": "Language understanding and generation systems.",
    "Computer Vision Engineer": "Image and video understanding systems.",
    "QA Automation Engineer": "Automated testing and release confidence.",
    "Database Administrator": "Database performance, integrity, and backup.",
    "Solutions Architect": "System blueprints and technical decision-making.",
    "Analytics Engineer": "Modelling and transforming analytics data.",
    "Business Intelligence Analyst": "KPIs, reports, and decision support.",
}


def seed_careers() -> int:
    with SessionLocal() as db:
        for name, requirements in CAREERS.items():
            career = get_or_create(
                db,
                CareerRole,
                name=name,
                defaults={"description": DESCRIPTIONS.get(name, f"{name} career profile")},
            )
            for skill_name, importance in requirements.items():
                skill = db.query(Skill).filter_by(name=skill_name).one()
                get_or_create(
                    db,
                    CareerSkill,
                    career_id=career.id,
                    skill_id=skill.id,
                    defaults={"importance": importance, "target_proficiency": importance},
                )
        db.commit()
    return len(CAREERS)


if __name__ == "__main__":
    print(f"Seeded {seed_careers()} careers.")
