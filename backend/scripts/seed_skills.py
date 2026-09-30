"""Idempotently seed the canonical skill vocabulary (56 skills). Run from backend/."""
from app.database import SessionLocal
from app.models.skill import Skill
from scripts._seed import get_or_create

SKILLS = {
    "Programming": ["Python", "Java", "JavaScript", "TypeScript", "C++", "SQL", "Bash", "Git"],
    "Web Development": ["HTML", "CSS", "React", "Node.js", "FastAPI", "REST APIs", "GraphQL", "Authentication"],
    "Data": ["Data Structures", "Algorithms", "Pandas", "NumPy", "Excel", "Data Visualization", "ETL", "Data Modeling", "Statistics"],
    "Machine Learning": ["Machine Learning", "Deep Learning", "NLP", "Computer Vision", "Scikit-learn", "TensorFlow", "PyTorch", "MLOps"],
    "Databases": ["PostgreSQL", "MySQL", "MongoDB", "Redis", "Neo4j", "Database Design"],
    "Cloud & DevOps": ["Docker", "Kubernetes", "AWS", "CI/CD", "Linux", "Terraform"],
    "Software Engineering": ["System Design", "Testing", "Object-Oriented Programming", "Design Patterns", "Agile", "Debugging"],
    "Security": ["Cybersecurity", "Network Security", "Cryptography", "OWASP", "Incident Response"],
}
ALIASES = {
    "Python": ["Python 3"], "SQL": ["Structured Query Language"], "PostgreSQL": ["Postgres"],
    "JavaScript": ["JS", "ECMAScript"], "TypeScript": ["TS"], "REST APIs": ["REST", "RESTful API"],
    "Object-Oriented Programming": ["OOP"], "CI/CD": ["continuous integration", "continuous delivery"],
    "Data Visualization": ["data viz"], "Statistics": ["statistical analysis"],
    "Machine Learning": ["ML"], "Deep Learning": ["DL"], "NLP": ["Natural Language Processing"],
    "Neo4j": ["graph database"], "Excel": ["MS Excel", "Microsoft Excel"],
}

def seed_skills() -> int:
    with SessionLocal() as db:
        count = 0
        for category, names in SKILLS.items():
            for name in names:
                get_or_create(db, Skill, name=name, defaults={"category": category, "aliases": ALIASES.get(name, [])})
                count += 1
        db.commit()
    return count

if __name__ == "__main__":
    print(f"Seeded {seed_skills()} canonical skills.")
