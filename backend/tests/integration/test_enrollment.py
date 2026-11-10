from sqlalchemy import select

from app.database import SessionLocal
from app.models import Classroom, EnrollmentRequest, StudentProfile, User
from tests.conftest import register


def _classroom(client, teacher):
    me = client.get("/api/auth/me", headers=teacher["headers"]).json()
    with SessionLocal() as db:
        room = Classroom(name="Enrollment Test Room", teacher_user_id=me["id"])
        db.add(room)
        db.commit()
        db.refresh(room)
        return room.id


def test_request_duplicate_and_rejected_repeat_policy(client, student, teacher):
    room = _classroom(client, teacher)
    url = f"/api/student/classrooms/{room}/enrollment-request"
    first = client.post(url, headers=student["headers"])
    second = client.post(url, headers=student["headers"])
    assert first.status_code == second.status_code == 201
    assert first.json()["request_id"] == second.json()["request_id"]
    assert first.json()["status"] == "pending"
    response = client.post(f"/api/teacher/enrollment-requests/{first.json()['request_id']}/respond",
                           headers=teacher["headers"], json={"approve": False})
    assert response.json()["status"] == "rejected"
    repeated = client.post(url, headers=student["headers"])
    assert repeated.json()["request_id"] == first.json()["request_id"]
    assert repeated.json()["status"] == "rejected"
    user_id = client.get("/api/auth/me", headers=student["headers"]).json()["id"]
    with SessionLocal() as db:
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))
        requests = db.scalars(select(EnrollmentRequest).where(
            EnrollmentRequest.student_id == profile.id,
            EnrollmentRequest.classroom_id == room,
        )).all()
        assert len(requests) == 1
        assert requests[0].id == first.json()["request_id"]
        assert requests[0].status == "rejected"


def test_teacher_cannot_decide_other_teachers_request(client, student, teacher):
    room = _classroom(client, teacher)
    req = client.post(f"/api/student/classrooms/{room}/enrollment-request",
                      headers=student["headers"]).json()
    other = register(client)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == other["email"]))
        user.role = "teacher"
        db.commit()
    other = {"headers": {"Authorization": f"Bearer {client.post('/api/auth/login', json={'email': other['email'], 'password': 'secure-password'}).json()['access_token']}"}}
    denied = client.post(f"/api/teacher/enrollment-requests/{req['request_id']}/respond",
                         headers=other["headers"], json={"approve": True})
    assert denied.status_code == 403
