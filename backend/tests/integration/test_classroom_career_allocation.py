from sqlalchemy import select

from app.database import SessionLocal
from app.models import CareerRole, Classroom, User
from tests.conftest import register


def _create_classroom(teacher_email: str, career_id: int, name: str) -> int:
    with SessionLocal() as db:
        teacher_id = db.scalar(select(User.id).where(User.email == teacher_email))
        classroom = Classroom(
            name=name,
            teacher_user_id=teacher_id,
            career_role_id=career_id,
        )
        db.add(classroom)
        db.commit()
        return classroom.id


def test_admin_can_list_eligible_teachers_and_reassign_classroom(
    client, admin, teacher, student, reference_data
):
    classroom_id = _create_classroom(
        teacher["email"], reference_data["career_id"], "Allocation test classroom"
    )
    candidate = register(client, full_name="Second Teacher")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == candidate["email"]))
        user.role = "teacher"
        db.commit()
        candidate_id = user.id

    classrooms = client.get(
        "/api/admin/analytics/classrooms-with-careers", headers=admin["headers"]
    )
    assert classrooms.status_code == 200
    classroom = next(
        row
        for row in classrooms.json()["classrooms"]
        if row["classroom_id"] == classroom_id
    )
    assert classroom["teacher_id"] is not None
    assert classroom["career_role"] == "Contract Backend Engineer"

    teachers = client.get(
        "/api/admin/analytics/available-teachers", headers=admin["headers"]
    )
    assert teachers.status_code == 200
    assert isinstance(teachers.json(), list)
    teacher_ids = {row["id"] for row in teachers.json()}
    assert candidate_id in teacher_ids

    for account in (student, teacher):
        assert client.get(
            "/api/admin/analytics/available-teachers", headers=account["headers"]
        ).status_code == 403

    reassigned = client.post(
        f"/api/admin/analytics/classrooms/{classroom_id}/assign-teacher/{candidate_id}",
        headers=admin["headers"],
        json={},
    )
    assert reassigned.status_code == 200, reassigned.text
    with SessionLocal() as db:
        assert db.get(Classroom, classroom_id).teacher_user_id == candidate_id


def test_available_teachers_excludes_unverified_accounts(client, admin):
    candidate = register(client, full_name="Unverified Teacher")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == candidate["email"]))
        user.role = "teacher"
        user.email_verified_at = None
        db.commit()
        candidate_id = user.id

    response = client.get("/api/admin/analytics/available-teachers", headers=admin["headers"])
    assert response.status_code == 200
    assert candidate_id not in {row["id"] for row in response.json()}


def test_student_classroom_catalog_matches_saved_career_goal(
    client, targeted_student, teacher, reference_data
):
    matching_id = _create_classroom(
        teacher["email"], reference_data["career_id"], "Matching career classroom"
    )
    with SessionLocal() as db:
        other_career = CareerRole(name="Unrelated allocation career")
        db.add(other_career)
        db.flush()
        teacher_id = db.scalar(select(User.id).where(User.email == teacher["email"]))
        db.add(
            Classroom(
                name="Other career classroom",
                teacher_user_id=teacher_id,
                career_role_id=other_career.id,
            )
        )
        db.commit()

    response = client.get("/api/student/classrooms", headers=targeted_student["headers"])
    assert response.status_code == 200
    classrooms = response.json()
    assert matching_id in {row["classroom_id"] for row in classrooms}
    assert "Other career classroom" not in {row["name"] for row in classrooms}


def test_teacher_dashboard_includes_classroom_career_role(client, teacher, reference_data):
    _create_classroom(
        teacher["email"], reference_data["career_id"], "Teacher career classroom"
    )

    response = client.get("/api/teacher/dashboard", headers=teacher["headers"])
    assert response.status_code == 200
    classroom = next(
        row
        for row in response.json()["classrooms"]
        if row["name"] == "Teacher career classroom"
    )
    assert classroom["career_role"] == "Contract Backend Engineer"
