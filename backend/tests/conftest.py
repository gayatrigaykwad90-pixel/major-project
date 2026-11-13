"""Point the test suite at a disposable database and upload directory.

The application reads ``DATABASE_URL``/``UPLOAD_DIR`` when ``app.config`` is
first imported, and pytest imports this file before collecting test modules, so
setting the variables here keeps every run isolated from the developer database
in ``backend/edugraph.db``.
"""

import os
import shutil
import tempfile
from pathlib import Path
from uuid import uuid4

import pytest

PASSWORD = "secure-password"

_TEMP_ROOT = Path(tempfile.mkdtemp(prefix="edugraph-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{_TEMP_ROOT / 'tests.db'}"
os.environ["UPLOAD_DIR"] = str(_TEMP_ROOT / "uploads")
os.environ["APP_ENV"] = "development"
os.environ["ALLOW_DEMO_ACCOUNTS"] = "false"
os.environ["EMAIL_VERIFICATION_REQUIRED_FOR_STUDENT_LOGIN"] = "true"
os.environ["JWT_SECRET"] = "test-only-secret"
os.environ["NEO4J_URI"] = "bolt://localhost:1"
os.environ["NEO4J_PASSWORD"] = "unused"


@pytest.fixture()
def client():
    """A TestClient with lifespan applied (same startup path as uvicorn)."""
    from fastapi.testclient import TestClient

    from app import main as app_main
    from app.graph import graph_builder
    from app.main import app

    # Dashboard and API contract tests exercise SQL-backed behavior. Avoid a
    # network connectivity timeout against the intentionally unavailable test
    # Neo4j URI; graph projections already have an offline fallback.
    graph_builder.initialize_schema = lambda: False
    # app.main imports the function directly, so patch its bound reference too;
    # otherwise TestClient startup still attempts a real Neo4j connection.
    app_main.initialize_schema = lambda: False
    graph_builder.sync_student_skills = lambda _db, _student_id: False

    with TestClient(app) as test_client:
        yield test_client


def register(
    client,
    *,
    full_name: str = "Test Student",
    email: str | None = None,
    password: str = PASSWORD,
) -> dict:
    """Create, verify through the queued test message, and sign in as a student."""
    email = email or f"{uuid4().hex}@example.com"
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
        },
    )
    assert response.status_code == 201, response.text
    verify_registered_email(client, email)
    return login(client, email, password)


def verify_registered_email(client, email: str) -> None:
    """Test-only bridge that reads the queued message, never production API output."""
    from sqlalchemy import select

    from app.database import SessionLocal
    from app.models import EmailNotificationOutbox

    with SessionLocal() as db:
        message = db.scalar(
            select(EmailNotificationOutbox)
            .where(
                EmailNotificationOutbox.recipient_email == email.lower(),
                EmailNotificationOutbox.notification_type == "email_verification",
            )
            .order_by(EmailNotificationOutbox.id.desc())
        )
        assert message is not None
        event_key = message.event_key
    from app.services.email_verification import verification_token_for_event

    token = verification_token_for_event(event_key)
    verified = client.post("/api/auth/verify-email", json={"token": token})
    assert verified.status_code == 200, verified.text


def login(client, email: str, password: str = PASSWORD) -> dict:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {
        "email": email,
        "headers": {"Authorization": f"Bearer {response.json()['access_token']}"},
    }


def promote(email: str, role: str) -> None:
    """Switch a registered account to staff; ``require_role`` reads the stored role."""
    from app.database import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        db.query(User).filter_by(email=email).one().role = role
        db.commit()


@pytest.fixture()
def student(client):
    return register(client)


@pytest.fixture()
def teacher(client):
    account = register(client, full_name="Test Teacher")
    promote(account["email"], "teacher")
    return login(client, account["email"])


@pytest.fixture()
def admin(client):
    account = register(client, full_name="Test Admin")
    promote(account["email"], "placement_admin")
    return login(client, account["email"])


@pytest.fixture()
def reference_data():
    """Skills, one career, one resource and one course shared by many tests.

    Career/skill rows are shared across tests on purpose: readiness, gap and
    recommendation maths need at least one complete career to reason about.
    """
    from app.database import SessionLocal
    from app.models import (
        CareerRole,
        CareerSkill,
        Course,
        CourseSkill,
        CurriculumSkill,
        CurriculumSubject,
        LearningResource,
        ResourceSkill,
        Skill,
    )
    from scripts._seed import get_or_create

    with SessionLocal() as db:
        skills = {
            name: get_or_create(
                db, Skill, name=name, defaults={"category": category, "aliases": []}
            )
            for name, category in [
                ("Python", "technical"),
                ("FastAPI", "technical"),
                ("PostgreSQL", "technical"),
                ("Docker", "technical"),
            ]
        }
        career = get_or_create(
            db,
            CareerRole,
            name="Contract Backend Engineer",
            defaults={"description": "Career fixture for API contract tests"},
        )
        for name, importance in [("Python", 0.9), ("FastAPI", 0.8), ("PostgreSQL", 0.7)]:
            get_or_create(
                db,
                CareerSkill,
                career_id=career.id,
                skill_id=skills[name].id,
                defaults={"importance": importance, "target_proficiency": importance},
            )
        resource = get_or_create(
            db,
            LearningResource,
            title="Contract FastAPI Foundations",
            defaults={
                "url": "https://example.com/fastapi-foundations",
                "resource_type": "course",
                "description": "Build and deploy a FastAPI service.",
            },
        )
        get_or_create(db, ResourceSkill, resource_id=resource.id, skill_id=skills["FastAPI"].id)
        course = get_or_create(
            db, Course, name="Contract Backend Systems", defaults={"provider": "EduGraph Academy"}
        )
        get_or_create(db, CourseSkill, course_id=course.id, skill_id=skills["Python"].id)
        # Curriculum coverage is a separate table pair; a university-less subject
        # applies to every student, which lets a test prove coverage is excluded.
        subject = get_or_create(
            db, CurriculumSubject, name="Contract Programming Core", defaults={"university": None}
        )
        get_or_create(db, CurriculumSkill, subject_id=subject.id, skill_id=skills["Python"].id)
        db.commit()
        return {
            "career_id": career.id,
            "resource_id": resource.id,
            "skill_ids": {name: skill.id for name, skill in skills.items()},
        }


@pytest.fixture()
def targeted_student(client, student, reference_data):
    """A student that aims at the fixture career and already knows Python."""
    from sqlalchemy import select

    from app.database import SessionLocal
    from app.models import SkillEvidence, StudentProfile, StudentSkill

    profile = client.get("/api/profile", headers=student["headers"]).json()
    updated = client.put(
        "/api/profile",
        headers=student["headers"],
        json={
            "university": "Test University",
            "degree": "B.Tech CSE",
            "graduation_year": 2027,
            "target_career_id": reference_data["career_id"],
        },
    )
    assert updated.status_code == 200, updated.text
    profile = updated.json()
    python_id = reference_data["skill_ids"]["Python"]
    with SessionLocal() as db:
        student_profile = db.scalar(
            select(StudentProfile).where(StudentProfile.user_id == profile["user_id"])
        )
        # proficiency/confidence are stored as percentages (0-100); freshness decays 0-1.
        db.add(
            StudentSkill(
                student_id=student_profile.id,
                skill_id=python_id,
                proficiency=90.0,
                confidence=90.0,
                freshness=0.9,
                status="evidence_supported",
            )
        )
        db.add(
            SkillEvidence(
                student_id=student_profile.id,
                skill_id=python_id,
                source_table="projects",
                source_id=student_profile.id,
                strength=0.9,
            )
        )
        db.commit()
        return {**student, "profile_id": student_profile.id, "profile": profile}


@pytest.fixture(autouse=True)
def _reset_rate_limiters():
    """Every test starts and ends with empty login and upload throttles."""
    from app.api.routes.auth import verification_account_limiter, verification_ip_limiter
    from app.core.rate_limit import ai_coach_rate_limiter, login_rate_limiter, upload_rate_limiter

    login_rate_limiter.clear()
    upload_rate_limiter.clear()
    ai_coach_rate_limiter.clear()
    verification_ip_limiter.clear()
    verification_account_limiter.clear()
    yield
    login_rate_limiter.clear()
    upload_rate_limiter.clear()
    ai_coach_rate_limiter.clear()
    verification_ip_limiter.clear()
    verification_account_limiter.clear()


def pytest_sessionfinish(session, exitstatus) -> None:
    shutil.rmtree(_TEMP_ROOT, ignore_errors=True)
