"""Cross-role authorization checks: identity, role and scope all come from the
session on the server. Every case is a direct API call — the way a user would
probe the API by hand — never a UI click.

Covers the acceptance matrix: students own their data only, teachers own their
classrooms only, admins get aggregates only, and neither a path id nor a JWT
claim can be tampered with to widen access.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from jose import jwt
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models.classroom import Classroom
from app.models.student import StudentProfile
from app.models.user import User
from tests.conftest import register

STUDENT_ENDPOINTS_GET = [
    "/api/student/dashboard",
    "/api/profile",
    "/api/readiness",
    "/api/skills",
    "/api/skills/catalog",
    "/api/recommendations",
    "/api/progress",
    "/api/curriculum-gap",
    "/api/documents",
]
TEACHER_ENDPOINTS_GET = [
    "/api/teacher/dashboard",
    "/api/teacher/students",
    "/api/teacher/classrooms",
]
ADMIN_ENDPOINTS = [
    "/api/admin/analytics/overview",
    "/api/admin/analytics/careers",
    "/api/admin/analytics/classrooms",
    "/api/admin/analytics/dashboard",
]


def _profile_of(db, email: str) -> StudentProfile:
    return db.scalar(
        select(StudentProfile)
        .join(User, User.id == StudentProfile.user_id)
        .where(User.email == email)
    )


def test_me_requires_a_session(client) -> None:
    assert client.get("/api/auth/me").status_code == 401


def test_auth_me_reports_the_persisted_role(client, student, teacher, admin) -> None:
    for account, role in ((student, "student"), (teacher, "teacher"), (admin, "placement_admin")):
        response = client.get("/api/auth/me", headers=account["headers"])
        assert response.status_code == 200
        body = response.json()
        assert body["role"] == role
        assert body["email"] == account["email"]
        assert body["id"] > 0 and body["full_name"]


def test_student_cannot_reach_teacher_or_admin_endpoints(client, student) -> None:
    for path in TEACHER_ENDPOINTS_GET + ADMIN_ENDPOINTS:
        assert client.get(path, headers=student["headers"]).status_code == 403, path
    note = client.post(
        "/api/teacher/students/1/notes", headers=student["headers"], json={"note": "x"}
    )
    assert note.status_code == 403


def test_teacher_cannot_reach_student_or_admin_endpoints(client, teacher) -> None:
    for path in STUDENT_ENDPOINTS_GET + ADMIN_ENDPOINTS:
        assert client.get(path, headers=teacher["headers"]).status_code == 403, path


def test_admin_cannot_reach_student_or_teacher_endpoints(client, admin) -> None:
    for path in STUDENT_ENDPOINTS_GET + TEACHER_ENDPOINTS_GET:
        assert client.get(path, headers=admin["headers"]).status_code == 403, path


def test_staff_cannot_submit_student_skill_claims(client, teacher, admin) -> None:
    for account in (teacher, admin):
        response = client.post("/api/skills/claims", headers=account["headers"],
                               json={"skill_ids": [1]})
        assert response.status_code == 403


def test_forged_role_claim_in_token_is_ignored(client, student) -> None:
    """Authorization reads users.role from the database, never the JWT claim."""
    with SessionLocal() as db:
        user_id = db.scalar(select(User.id).where(User.email == student["email"]))
    forged = jwt.encode(
        {
            "sub": str(user_id),
            "role": "placement_admin",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    headers = {"Authorization": f"Bearer {forged}"}
    assert client.get("/api/admin/analytics/overview", headers=headers).status_code == 403
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["role"] == "student"


def test_student_cannot_read_another_students_graph(client, student) -> None:
    """Swapping the path id for a classmate's profile id returns no data (IDOR)."""
    classmate = register(client, email=f"{uuid4().hex}@example.com", full_name="Classmate")
    classmate_headers = classmate["headers"]
    classmate_profile_id = client.get("/api/profile", headers=classmate_headers).json()["id"]
    response = client.get(f"/api/graph/student/{classmate_profile_id}", headers=student["headers"])
    assert response.status_code == 200
    assert response.json() == {"nodes": [], "edges": []}


def test_teacher_classrooms_and_roster_are_scoped_to_owner(client, teacher, student) -> None:
    with SessionLocal() as db:
        teacher_user = db.scalar(select(User).where(User.email == teacher["email"]))
        profile = _profile_of(db, student["email"])
        room = Classroom(name="Class 10-A", teacher_user_id=teacher_user.id)
        db.add(room)
        db.flush()
        profile.classroom_id = room.id
        db.commit()
        room_id, profile_id = room.id, profile.id

    rooms = client.get("/api/teacher/classrooms", headers=teacher["headers"]).json()
    assert rooms == [{
        "classroom_id": room_id,
        "name": "Class 10-A",
        "student_count": 1,
        "career_role": None,
    }]
    dashboard = client.get("/api/teacher/dashboard", headers=teacher["headers"])
    assert dashboard.status_code == 200
    assert dashboard.json()["classrooms"] == rooms
    assert dashboard.json()["student_count"] == 1
    assert "email" not in str(dashboard.json()) and "full_name" not in str(dashboard.json())
    roster = client.get("/api/teacher/students", headers=teacher["headers"]).json()
    assert [row["student_id"] for row in roster] == [profile_id]
    detail = client.get(f"/api/teacher/students/{profile_id}", headers=teacher["headers"])
    assert detail.status_code == 200


def test_teacher_cannot_touch_students_outside_their_classrooms(client, teacher, student) -> None:
    """The student fixture is enrolled under a different teacher: 404, no roster entry."""
    with SessionLocal() as db:
        owner = User(
            email=f"owner-{uuid4().hex}@example.com",
            password_hash="unused",
            full_name="Other Teacher",
            role="teacher",
        )
        db.add(owner)
        db.flush()
        profile = _profile_of(db, student["email"])
        room = Classroom(name="Someone else's class", teacher_user_id=owner.id)
        db.add(room)
        db.flush()
        profile.classroom_id = room.id
        db.commit()
        profile_id = profile.id

    assert (
        client.get(f"/api/teacher/students/{profile_id}", headers=teacher["headers"]).status_code
        == 404
    )
    assert client.get("/api/teacher/students", headers=teacher["headers"]).json() == []
    assert client.get("/api/teacher/classrooms", headers=teacher["headers"]).json() == []
    assert (
        client.get("/api/teacher/dashboard", headers=teacher["headers"]).json()["student_count"]
        == 0
    )
    note = client.post(
        f"/api/teacher/students/{profile_id}/notes",
        headers=teacher["headers"],
        json={"note": "should not save"},
    )
    assert note.status_code == 404


def test_student_dashboard_is_own_data_and_rejects_role_or_id_tampering(
    client, targeted_student, student, teacher, admin
) -> None:
    own = client.get("/api/student/dashboard", headers=targeted_student["headers"])
    other = client.get(
        "/api/student/dashboard?student_id=999999&user_id=1", headers=targeted_student["headers"]
    )
    assert own.status_code == other.status_code == 200
    assert own.json() == other.json()
    assert own.json()["career"]["career_id"] == targeted_student["profile"]["target_career_id"]
    assert (
        client.get("/api/student/dashboard?student_id=999", headers=teacher["headers"]).status_code
        == 403
    )
    assert (
        client.get("/api/student/dashboard?student_id=999", headers=admin["headers"]).status_code
        == 403
    )


def test_admin_dashboard_contains_aggregates_only(client, admin, targeted_student) -> None:
    response = client.get(
        "/api/admin/analytics/dashboard?student_id=1&teacher_id=1", headers=admin["headers"]
    )
    assert response.status_code == 200
    payload = response.json()
    serialized = str(payload)
    for private_key in (
        "student_id",
        "full_name",
        "email",
        "attempts",
        "evidence",
        "answer",
        "classroom_id",
    ):
        assert private_key not in serialized
    assert payload["total_students"] is None or payload["total_students"] >= 5
    assert "assessment_summary" in payload and "learning_activity" in payload
