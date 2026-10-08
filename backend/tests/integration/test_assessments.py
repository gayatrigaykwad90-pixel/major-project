"""Teacher assessments / skill validation: behaviour and security.

Deterministic fixtures only (no ML, no LLM): create/edit/publish,
student visibility scoping, submission + server-side grading, pass/fail,
duplicate-submission protection, assessment→evidence→skill integration,
results authorization, IDOR, answer-key protection, admin privacy.
"""
from sqlalchemy import select

from app.models import Skill
from tests.conftest import PASSWORD, login, promote


def _skill_id():
    from app.database import SessionLocal

    with SessionLocal() as db:
        skill = db.scalar(select(Skill).order_by(Skill.id))
        assert skill is not None
        return skill.id


def _classroom_id(client, teacher_headers):
    response = client.get("/api/teacher/classrooms", headers=teacher_headers)
    assert response.status_code == 200, response.text
    rooms = response.json()
    if not rooms:
        from app.database import SessionLocal
        from app.models import Classroom

        teacher_id = client.get("/api/auth/me", headers=teacher_headers).json()["id"]
        with SessionLocal() as db:
            db.add(Classroom(name="Assessment Test Room", teacher_user_id=teacher_id))
            db.commit()
        rooms = client.get("/api/teacher/classrooms", headers=teacher_headers).json()
    assert rooms, "teacher classroom missing"
    return rooms[0]["classroom_id"]


def _enroll(client, headers, classroom_id):
    from app.database import SessionLocal
    from app.models import StudentProfile

    with SessionLocal() as db:
        me = client.get("/api/auth/me", headers=headers).json()
        db.scalar(select(StudentProfile).where(
            StudentProfile.user_id == me["id"])).classroom_id = classroom_id
        db.commit()


def _make_assessment(client, teacher_headers, skill_id, classroom_id):
    response = client.post("/api/teacher/assessments", headers=teacher_headers, json={
        "title": "Python Fundamentals Test", "description": "Validates core Python knowledge.",
        "skill_id": skill_id, "classroom_id": classroom_id,
        "duration_minutes": 30, "passing_score": 60.0})
    assert response.status_code == 201, response.text
    return response.json()


def _add_questions(client, teacher_headers, assessment_id):
    questions = [
        {"question_type": "multiple_choice", "prompt": "What is 2 + 2 in Python?",
         "options": ["3", "4", "5"], "correct_option": 1,
         "difficulty": "easy", "marks": 5.0, "explanation": "2 + 2 is 4."},
        {"question_type": "true_false", "prompt": "Python lists are immutable.",
         "options": ["True", "False"], "correct_option": 1,
         "difficulty": "medium", "marks": 5.0, "explanation": "Lists are mutable."},
    ]
    created = []
    for question in questions:
        response = client.post(f"/api/teacher/assessments/{assessment_id}/questions",
                               json=question, headers=teacher_headers)
        assert response.status_code == 201, response.text
        created.append(response.json())
    return created


def _publish(client, teacher_headers, assessment_id):
    response = client.post(f"/api/teacher/assessments/{assessment_id}/publish",
                           headers=teacher_headers)
    assert response.status_code == 200, response.text


def test_teacher_create_edit_publish_assessment(client, teacher, reference_data):
    headers = teacher["headers"]
    skill_id = reference_data["skill_ids"]["Python"]
    room = _classroom_id(client, headers)

    created = _make_assessment(client, headers, skill_id, room)
    assert created["status"] == "draft"
    assessment_id = created["assessment_id"]

    updated = client.patch(f"/api/teacher/assessments/{assessment_id}", headers=headers,
                           json={"title": "Renamed Test"})
    assert updated.status_code == 200, updated.text
    assert updated.json()["title"] == "Renamed Test"

    _add_questions(client, headers, assessment_id)
    _publish(client, headers, assessment_id)
    unpublished = client.post(f"/api/teacher/assessments/{assessment_id}/unpublish",
                              headers=headers)
    assert unpublished.status_code == 200 and unpublished.json()["status"] == "draft"


def test_student_sees_published_assessment_in_own_classroom(client, teacher, student):
    skill_id, room = _skill_id(), _classroom_id(client, teacher["headers"])
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, teacher["headers"], skill_id, room)
    _add_questions(client, teacher["headers"], created["assessment_id"])
    _publish(client, teacher["headers"], created["assessment_id"])

    visible = client.get("/api/assessments", headers=student["headers"])
    assert visible.status_code == 200, visible.text
    assert any(row["assessment_id"] == created["assessment_id"] for row in visible.json())


def test_unauthorized_student_cannot_access_other_classroom_assessment(client, teacher, student):
    from app.database import SessionLocal
    from app.models import Assessment, Classroom, User

    headers, room = teacher["headers"], _classroom_id(client, teacher["headers"])
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, headers, _skill_id(), room)
    with SessionLocal() as db:
        other_teacher = User(email="other-teacher@example.com", password_hash="x",
                             full_name="Other", role="teacher")
        db.add(other_teacher)
        db.flush()
        other_room = Classroom(name="Other Room", teacher_user_id=other_teacher.id)
        db.add(other_room)
        db.flush()
        db.get(Assessment, created["assessment_id"]).classroom_id = other_room.id
        db.commit()
    assert client.post(f"/api/assessments/{created['assessment_id']}/attempts",
                       headers=student["headers"]).status_code == 404

def test_student_submit_graded_and_evidence_created(client, teacher, student, reference_data):
    from app.database import SessionLocal
    from app.models import SkillEvidence, StudentProfile

    teacher_headers, student_headers = teacher["headers"], student["headers"]
    skill_id = reference_data["skill_ids"]["Python"]
    room = _classroom_id(client, teacher_headers)
    _enroll(client, student_headers, room)
    created = _make_assessment(client, teacher_headers, skill_id, room)
    questions = _add_questions(client, teacher_headers, created["assessment_id"])
    _publish(client, teacher_headers, created["assessment_id"])

    started = client.post(f"/api/assessments/{created['assessment_id']}/attempts",
                          headers=student_headers)
    assert started.status_code == 201, started.text
    attempt_id = started.json()["attempt_id"]
    assert all("correct_option" not in q for q in started.json()["questions"])

    submitted = client.post(
        f"/api/assessments/attempts/{attempt_id}/submit", headers=student_headers,
        json={"answers": [{"question_id": questions[0]["question_id"], "chosen_option": 1},
                  {"question_id": questions[1]["question_id"], "chosen_option": 0}]})
    assert submitted.status_code == 200, submitted.text
    body = submitted.json()
    assert body["raw_score"] == 5.0 and body["max_score"] == 10.0
    assert body["percentage"] == 50.0 and body["passed"] is False
    result = client.get(f"/api/assessments/attempts/{attempt_id}", headers=student_headers)
    assert result.status_code == 200, result.text
    assert result.json()["difficulty_breakdown"] == {"easy": 100.0, "medium": 0.0}

    second = client.post(f"/api/assessments/{created['assessment_id']}/attempts",
                         headers=student_headers)
    second_id = second.json()["attempt_id"]
    assert second_id != attempt_id
    perfect = client.post(
        f"/api/assessments/attempts/{second_id}/submit", headers=student_headers,
        json={"answers": [{"question_id": questions[0]["question_id"], "chosen_option": 1},
                  {"question_id": questions[1]["question_id"], "chosen_option": 1}]})
    assert perfect.json()["percentage"] == 100.0 and perfect.json()["passed"] is True

    with SessionLocal() as db:
        me = client.get("/api/auth/me", headers=student_headers).json()
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == me["id"]))
        rows = db.scalars(select(SkillEvidence).where(
            SkillEvidence.student_id == profile.id, SkillEvidence.skill_id == skill_id,
            SkillEvidence.source_table == "assessments")).all()
        assert len(rows) == 1 and rows[0].strength == 1.0
    history = client.get(f"/api/assessments/{created['assessment_id']}/attempts",
                         headers=student_headers)
    assert [row["attempt_number"] for row in history.json()] == [1, 2]


def test_duplicate_submission_returns_stored_result(client, teacher, student, reference_data):
    teacher_headers, student_headers = teacher["headers"], student["headers"]
    skill_id = reference_data["skill_ids"]["Python"]
    room = _classroom_id(client, teacher_headers)
    _enroll(client, student_headers, room)
    created = _make_assessment(client, teacher_headers, skill_id, room)
    questions = _add_questions(client, teacher_headers, created["assessment_id"])
    _publish(client, teacher_headers, created["assessment_id"])
    attempt_id = client.post(f"/api/assessments/{created['assessment_id']}/attempts",
                             headers=student_headers).json()["attempt_id"]
    payload = {"answers": [{"question_id": questions[0]["question_id"], "chosen_option": 1}]}
    first = client.post(f"/api/assessments/attempts/{attempt_id}/submit",
                        headers=student_headers, json=payload)
    assert first.status_code == 200
    repeat = client.post(f"/api/assessments/attempts/{attempt_id}/submit",
                         headers=student_headers, json=payload)
    assert repeat.status_code == 200 and repeat.json() == first.json()
