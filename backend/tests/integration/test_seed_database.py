"""The demo seed must provision all three roles idempotently."""
from collections import Counter

import pytest
from sqlalchemy import select

from app.config import settings
from app.core.security import hash_password
from app.database import SessionLocal
from app.models import Classroom, StudentProfile, User
from scripts.seed_database import seed_database

DEMO_EMAILS = ("rahul@example.com", "teacher@example.com", "admin@example.com")
TEST_DEMO_PASSWORD = "test-only-demo-seed-password"
TEST_LEGACY_PASSWORD = "legacy-test-only-password"


def _snapshot(db):
    """Everything the seed is allowed to create, in a comparable form."""
    users = [(u.email, u.role) for u in db.scalars(select(User).order_by(User.id))]
    rooms = [(c.id, c.name, c.teacher_user_id)
             for c in db.scalars(select(Classroom).order_by(Classroom.id))]
    enrolled = [(p.user_id, p.classroom_id)
                for p in db.scalars(select(StudentProfile)
                                    .where(StudentProfile.classroom_id.is_not(None)))]
    return users, rooms, enrolled


def test_seed_provisions_all_roles_and_is_idempotent(client, monkeypatch):
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "allow_demo_accounts", True)
    monkeypatch.setattr(settings, "demo_seed_password", TEST_DEMO_PASSWORD)
    seed_database()
    with SessionLocal() as db:
        first = _snapshot(db)
        for email in DEMO_EMAILS:
            db.scalar(select(User).where(User.email == email)).password_hash = hash_password(
                TEST_LEGACY_PASSWORD
            )
        db.commit()
    # A second run must not duplicate users, classrooms, or enrollments.
    seed_database()
    with SessionLocal() as db:
        second = _snapshot(db)
        users, rooms, enrolled = second

        assert first == second, "re-running the seed changed existing rows"

        email_counts = Counter(email for email, _ in users)
        for email in DEMO_EMAILS:
            assert email_counts[email] == 1, f"duplicate seed account for {email}"

        roles = dict(users)
        assert roles["rahul@example.com"] == "student"
        assert roles["teacher@example.com"] == "teacher"
        assert roles["admin@example.com"] == "placement_admin"

        demo_rooms = [(cid, teacher) for cid, name, teacher in rooms
                      if name == "Demo Classroom"]
        assert len(demo_rooms) == 1, "demo classroom was duplicated"
        classroom_id, teacher_user_id = demo_rooms[0]
        teacher_id = db.scalar(select(User.id).where(User.email == "teacher@example.com"))
        assert teacher_user_id == teacher_id

        rahul_id = db.scalar(select(User.id).where(User.email == "rahul@example.com"))
        assert (rahul_id, classroom_id) in enrolled, "Rahul is not enrolled in the classroom"

    # The seeded accounts must actually be able to authenticate.
    for email in DEMO_EMAILS:
        response = client.post("/api/auth/login",
                               json={"email": email, "password": TEST_DEMO_PASSWORD})
        assert response.status_code == 200, response.text
        old_password = client.post("/api/auth/login",
                                   json={"email": email, "password": TEST_LEGACY_PASSWORD})
        assert old_password.status_code == 401


def test_seed_database_refuses_production_even_with_demo_opt_in(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "allow_demo_accounts", True)
    monkeypatch.setattr(settings, "demo_seed_password", TEST_DEMO_PASSWORD)
    with pytest.raises(RuntimeError, match="Refusing to seed demo accounts in production"):
        seed_database()


def test_seed_database_requires_explicit_development_opt_in(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "allow_demo_accounts", False)
    monkeypatch.setattr(settings, "demo_seed_password", TEST_DEMO_PASSWORD)
    with pytest.raises(RuntimeError, match="Demo seeding is disabled"):
        seed_database()


def test_seed_database_requires_configured_password_before_seeding(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "allow_demo_accounts", True)
    monkeypatch.setattr(settings, "demo_seed_password", None)
    with pytest.raises(RuntimeError, match="DEMO_SEED_PASSWORD"):
        seed_database()
