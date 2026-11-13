"""Seed all reference data plus idempotent demo accounts for all three roles."""

from datetime import datetime, timezone

from sqlalchemy import select

from app.config import settings
from app.core.security import hash_password
from app.database import SessionLocal
from app.models.career import CareerRole
from app.models.certification import Certification
from app.models.classroom import Classroom
from app.models.course import Course
from app.models.education import Education
from app.models.project import Project
from app.models.skill import Skill
from app.models.student import StudentProfile
from app.models.user import User
from app.services.skill_service import record_evidence
from scripts._seed import get_or_create
from scripts.seed_careers import seed_careers
from scripts.seed_courses import seed_courses
from scripts.seed_prerequisites import seed_prerequisites
from scripts.seed_skills import seed_skills


def _require_demo_seeding_allowed() -> str:
    """Fail closed unless demo accounts were explicitly enabled for development."""
    environment = settings.app_env.strip().lower()
    if environment == "production":
        raise RuntimeError("Refusing to seed demo accounts in production.")
    if environment != "development" or not settings.allow_demo_accounts:
        raise RuntimeError(
            "Demo seeding is disabled. Set APP_ENV=development and "
            "ALLOW_DEMO_ACCOUNTS=true only for a local development database."
        )
    password = settings.demo_seed_password
    if not password or not password.strip():
        raise RuntimeError(
            "Demo seeding requires DEMO_SEED_PASSWORD to be configured "
            "for local development."
        )
    return password


def seed_demo_student() -> int:
    demo_password = _require_demo_seeding_allowed()
    with SessionLocal() as db:
        user = get_or_create(
            db,
            User,
            email="rahul@example.com",
            defaults={"full_name": "Rahul Sharma", "password_hash": hash_password(demo_password)},
        )
        user.password_hash = hash_password(demo_password)
        # This explicitly gated local demo identity is pre-verified so its
        # documented journey does not depend on a real email provider.
        if user.email_verified_at is None:
            user.email_verified_at = datetime.now(timezone.utc)
        # Aim the demo learner at a real career so readiness, gap-analysis,
        # recommendations, and the learning path all return populated payloads.
        target = db.query(CareerRole).filter_by(name="Data Analyst").one()
        profile = get_or_create(
            db,
            StudentProfile,
            user_id=user.id,
            defaults={
                "university": "Demo University",
                "degree": "B.Tech Computer Science",
                "graduation_year": 2027,
                "target_career_id": target.id,
            },
        )
        get_or_create(
            db,
            Education,
            student_id=profile.id,
            institution="Demo University",
            defaults={"degree": "B.Tech Computer Science"},
        )
        project_one = get_or_create(
            db,
            Project,
            student_id=profile.id,
            title="Skill Portfolio API",
            defaults={"description": "FastAPI and PostgreSQL portfolio service"},
        )
        project_two = get_or_create(
            db,
            Project,
            student_id=profile.id,
            title="Data Analysis Dashboard",
            defaults={"description": "Python analytics dashboard"},
        )
        get_or_create(
            db,
            Certification,
            student_id=profile.id,
            name="Python Fundamentals",
            defaults={"issuer": "EduGraph Academy"},
        )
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
        # Broaden the demo evidence: SQL/Pandas/visualisation from the analytics
        # course plus project corroboration, so readiness reports a real
        # "developing" score for the Data Analyst target instead of an empty one.
        sql = db.query(Skill).filter_by(name="SQL").one()
        pandas = db.query(Skill).filter_by(name="Pandas").one()
        dataviz = db.query(Skill).filter_by(name="Data Visualization").one()
        fastapi = db.query(Skill).filter_by(name="FastAPI").one()
        record_evidence(db, profile.id, sql.id, "courses", data_course.id)
        record_evidence(db, profile.id, pandas.id, "courses", data_course.id)
        record_evidence(db, profile.id, dataviz.id, "courses", data_course.id)
        record_evidence(db, profile.id, pandas.id, "projects", project_two.id)
        record_evidence(db, profile.id, dataviz.id, "projects", project_two.id)
        record_evidence(db, profile.id, fastapi.id, "projects", project_one.id)
        db.commit()
        return profile.id


def seed_demo_staff(profile_id: int) -> tuple[int, int, int]:
    """Provision the demo teacher, placement admin, classroom, and enrollment.

    Mirrors the operator workflow from the README: set users.role, create the
    classroom with its teacher_user_id, then enroll the student profile.
    """
    demo_password = _require_demo_seeding_allowed()
    from app.models.enrollment import EnrollmentRequest

    with SessionLocal() as db:
        teacher = get_or_create(
            db,
            User,
            email="teacher@example.com",
            defaults={
                "full_name": "Priya Menon",
                "password_hash": hash_password(demo_password),
                "role": "teacher",
            },
        )
        teacher.password_hash = hash_password(demo_password)
        if teacher.email_verified_at is None:
            teacher.email_verified_at = datetime.now(timezone.utc)
        admin = get_or_create(
            db,
            User,
            email="admin@example.com",
            defaults={
                "full_name": "Suresh Rao",
                "password_hash": hash_password(demo_password),
                "role": "placement_admin",
            },
        )
        admin.password_hash = hash_password(demo_password)
        classroom = get_or_create(
            db, Classroom, name="Demo Classroom", defaults={"teacher_user_id": teacher.id}
        )
        profile = db.get(StudentProfile, profile_id)
        if profile.classroom_id != classroom.id:
            profile.classroom_id = classroom.id
        db.commit()

        # Create an approved enrollment request linking the student to the classroom.
        # This is required for dashboard and assessment access checks that verify
        # an approved enrollment request exists alongside the profile classroom_id.
        existing = db.scalar(
            select(EnrollmentRequest).where(
                EnrollmentRequest.student_id == profile.id,
                EnrollmentRequest.classroom_id == classroom.id,
            )
        )
        if existing is None:
            enrollment = EnrollmentRequest(
                student_id=profile.id,
                classroom_id=classroom.id,
                status="approved",
            )
            db.add(enrollment)
        db.commit()
        return teacher.id, admin.id, classroom.id


def seed_database() -> tuple[int, tuple[int, int, int]]:
    # Guard before reference data work as well: an accidental generic seed
    # invocation in production must have no side effects.
    _require_demo_seeding_allowed()
    seed_skills()
    seed_prerequisites()
    seed_careers()
    seed_courses()
    profile_id = seed_demo_student()
    return profile_id, seed_demo_staff(profile_id)


if __name__ == "__main__":
    profile_id, (teacher_id, admin_id, classroom_id) = seed_database()
    print(
        f"Seeded demo student Rahul (student_profile_id={profile_id}), "
        f"demo teacher (user_id={teacher_id}), demo admin (user_id={admin_id}), "
        f"and Demo Classroom (classroom_id={classroom_id})."
    )
