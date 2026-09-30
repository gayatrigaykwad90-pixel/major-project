"""Seed all reference data and one idempotent demo student, Rahul Sharma."""
from app.core.security import hash_password
from app.database import SessionLocal
from app.models.certification import Certification
from app.models.education import Education
from app.models.project import Project
from app.models.course import Course
from app.models.skill import Skill
from app.models.student import StudentProfile
from app.models.user import User
from app.services.skill_service import record_evidence
from scripts._seed import get_or_create
from scripts.seed_careers import seed_careers
from scripts.seed_courses import seed_courses
from scripts.seed_skills import seed_skills
from scripts.seed_prerequisites import seed_prerequisites

def seed_demo_student() -> int:
    with SessionLocal() as db:
        user = get_or_create(db, User, email="rahul@example.com",
            defaults={"full_name": "Rahul Sharma", "password_hash": hash_password("demo-password")})
        profile = get_or_create(db, StudentProfile, user_id=user.id,
            defaults={"university": "Demo University", "degree": "B.Tech Computer Science", "graduation_year": 2027})
        get_or_create(db, Education, student_id=profile.id, institution="Demo University",
                      defaults={"degree": "B.Tech Computer Science"})
        project_one = get_or_create(db, Project, student_id=profile.id, title="Skill Portfolio API",
                      defaults={"description": "FastAPI and PostgreSQL portfolio service"})
        project_two = get_or_create(db, Project, student_id=profile.id, title="Data Analysis Dashboard",
                      defaults={"description": "Python analytics dashboard"})
        get_or_create(db, Certification, student_id=profile.id, name="Python Fundamentals",
                      defaults={"issuer": "EduGraph Academy"})
        python = db.query(Skill).filter_by(name="Python").one()
        statistics = db.query(Skill).filter_by(name="Statistics").one()
        python_course = db.query(Course).filter_by(name="Python Foundations").one()
        data_course = db.query(Course).filter_by(name="Applied Data Analysis").one()
        # Python is corroborated by one course plus two independent projects.
        record_evidence(db, profile.id, python.id, "courses", python_course.id)
        record_evidence(db, profile.id, python.id, "projects", project_one.id)
        record_evidence(db, profile.id, python.id, "projects", project_two.id)
        # Statistics has only course evidence, intentionally yielding a low score.
        record_evidence(db, profile.id, statistics.id, "courses", data_course.id)
        db.commit()
        return profile.id

def seed_database() -> int:
    seed_skills(); seed_prerequisites(); seed_careers(); seed_courses()
    return seed_demo_student()

if __name__ == "__main__":
    print(f"Seeded demo student Rahul (student_profile_id={seed_database()}).")
