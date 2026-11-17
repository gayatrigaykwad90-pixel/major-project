"""Dashboard endpoint data and role isolation checks."""

from uuid import uuid4

from sqlalchemy import select

from app.database import SessionLocal
from app.models.classroom import Classroom
from app.models.student import StudentProfile
from app.models.user import User
from tests.conftest import register


def test_student_dashboard_uses_only_authenticated_profile(
    client, targeted_student, reference_data
):
    other = register(client, email=f"{uuid4().hex}@example.com", full_name="Private Peer")
    other_headers = other["headers"]
    response = client.get(
        "/api/student/dashboard?student_id=999999", headers=targeted_student["headers"]
    )
    assert response.status_code == 200
    body = response.json()
    assert body["career"]["career_id"] == targeted_student["profile"]["target_career_id"]
    assert "Private Peer" not in str(body)
    assert (
        client.get("/api/student/dashboard?student_id=1", headers=other_headers).json()["career"]
        is None
    )


def test_teacher_dashboard_contains_only_owned_class_aggregate(client, teacher, student):
    with SessionLocal() as db:
        owner = db.scalar(select(User).where(User.email == teacher["email"]))
        profile = db.scalar(select(StudentProfile).join(User).where(User.email == student["email"]))
        room = Classroom(name=f"Owned {uuid4().hex[:8]}", teacher_user_id=owner.id)
        db.add(room)
        db.flush()
        profile.classroom_id = room.id
        db.commit()
        room_name = room.name
    payload = client.get(
        "/api/teacher/dashboard?classroom_id=999", headers=teacher["headers"]
    ).json()
    assert [row["name"] for row in payload["classrooms"]] == [room_name]
    assert payload["student_count"] == 1
    assert "Private Peer" not in str(payload)


def test_admin_dashboard_is_aggregate_only_and_role_guarded(client, admin, teacher):
    payload = client.get(
        "/api/admin/analytics/dashboard?student_id=1", headers=admin["headers"]
    ).json()
    assert payload["total_students"] is None or payload["total_students"] >= 5
    assert "assessment_summary" in payload
    assert "learning_activity" in payload
    forbidden_fields = {
        "student_id",
        "user_id",
        "full_name",
        "email",
        "evidence",
        "answers",
        "attempts",
    }
    assert forbidden_fields.isdisjoint(payload)
    assert (
        client.get(
            "/api/admin/analytics/dashboard?role=placement_admin", headers=teacher["headers"]
        ).status_code
        == 403
    )


def test_student_dashboard_returns_empty_data_without_profile(client, student):
    from app.database import SessionLocal
    from app.models.student import StudentProfile
    from app.models.user import User

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == student["email"]))
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
        assert profile is not None
        db.delete(profile)
        db.commit()

    response = client.get("/api/student/dashboard", headers=student["headers"])

    assert response.status_code == 200
    assert response.json() == {
        "career": None,
        "readiness": None,
        "strengths": [],
        "gaps": [],
        "learn_first": None,
        "learning_path": [],
        "resources": [],
        "evidence": {"count": 0, "by_source": []},
        "assessments": [],
        "progress": {},
    }
