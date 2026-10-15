"""Teacher assessments / skill validation: behaviour and security.

Deterministic fixtures only (no ML, no LLM): create/edit/publish,
student visibility scoping, submission + server-side grading, pass/fail,
duplicate-submission protection, assessment→evidence→skill integration,
results authorization, IDOR, answer-key protection, admin privacy.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Skill
from app.models.assessment import AssessmentAttempt
from app.models.student_skill import SkillEvidence
from tests.conftest import login, promote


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

    # Canonical contract: a second submit is a 409 conflict, never a re-grade.
    repeat = client.post(f"/api/assessments/attempts/{attempt_id}/submit",
                         headers=student_headers, json=payload)
    assert repeat.status_code == 409, repeat.text
    assert repeat.json()["error_code"] == "ATTEMPT_ALREADY_SUBMITTED"

    # The conflict never mutates the stored grade — the result stays recoverable.
    stored = client.get(f"/api/assessments/attempts/{attempt_id}", headers=student_headers)
    assert stored.status_code == 200
    assert stored.json()["status"] == "graded"
    assert stored.json()["percentage"] == first.json()["percentage"]
    assert stored.json()["passed"] == first.json()["passed"]


# --- Results authorization, IDOR, admin privacy -----------------------------

def test_results_scoped_to_owning_teacher(client, teacher, student, reference_data):
    """Another teacher gets 404 — results never leak across owned classrooms."""
    from tests.conftest import register

    teacher_a = teacher["headers"]
    room = _classroom_id(client, teacher_a)
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, teacher_a, reference_data["skill_ids"]["Python"], room)
    questions = _add_questions(client, teacher_a, created["assessment_id"])
    _publish(client, teacher_a, created["assessment_id"])
    attempt_id = client.post(f"/api/assessments/{created['assessment_id']}/attempts",
                             headers=student["headers"]).json()["attempt_id"]
    client.post(f"/api/assessments/attempts/{attempt_id}/submit", headers=student["headers"],
                json={"answers": [{"question_id": questions[0]["question_id"],
                                   "chosen_option": 1}]})

    other = register(client, full_name="Other Teacher")
    promote(other["email"], "teacher")
    other_headers = login(client, other["email"])["headers"]
    assert client.get(f"/api/teacher/assessments/{created['assessment_id']}/results",
                      headers=other_headers).status_code == 404
    assert client.get(
        f"/api/teacher/assessments/{created['assessment_id']}/attempts/{attempt_id}/events",
        headers=other_headers).status_code == 404
    results = client.get(f"/api/teacher/assessments/{created['assessment_id']}/results",
                         headers=teacher_a)
    assert results.status_code == 200, results.text
    body = results.json()
    assert body["aggregates"]["total_violations"] == 0
    assert all("violation_count" in row for row in body["students"])


def test_attempt_idor_blocked_between_students(client, teacher, student, reference_data):
    """A second student cannot read, submit, or tag events onto someone else's attempt."""
    from tests.conftest import register

    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    questions = _add_questions(client, headers, created["assessment_id"])
    _publish(client, headers, created["assessment_id"])
    attempt_id = client.post(f"/api/assessments/{created['assessment_id']}/attempts",
                             headers=student["headers"]).json()["attempt_id"]

    intruder = register(client)
    _enroll(client, intruder["headers"], room)
    assert client.get(f"/api/assessments/attempts/{attempt_id}",
                      headers=intruder["headers"]).status_code == 404
    assert client.put(f"/api/assessments/attempts/{attempt_id}/answers",
                      headers=intruder["headers"],
                      json={"answers": [{"question_id": questions[0]["question_id"],
                                         "chosen_option": 1}]}).status_code == 404
    assert client.post(f"/api/assessments/attempts/{attempt_id}/submit",
                       headers=intruder["headers"],
                       json={"answers": []}).status_code == 404
    assert client.post(f"/api/assessments/attempts/{attempt_id}/events",
                       headers=intruder["headers"],
                       json={"event_type": "TAB_SWITCH"}).status_code == 404
    assert client.get(f"/api/assessments/attempts/{attempt_id}/events",
                      headers=intruder["headers"]).status_code == 404
    # The owner's attempt is untouched: still in progress with no events.
    mine = client.get(f"/api/assessments/attempts/{attempt_id}", headers=student["headers"])
    assert mine.status_code == 200 and mine.json()["status"] == "in_progress"
    events = client.get(f"/api/assessments/attempts/{attempt_id}/events",
                        headers=student["headers"])
    assert events.json()["violation_count"] == 0 and events.json()["events"] == []


def test_admin_cannot_use_assessment_endpoints(client, teacher, admin, reference_data):
    """placement_admin is outside the teacher/student exam flows entirely."""
    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    created = _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    _add_questions(client, headers, created["assessment_id"])
    _publish(client, headers, created["assessment_id"])

    admin_headers = admin["headers"]
    assert client.get("/api/teacher/assessments", headers=admin_headers).status_code == 403
    assert client.get(f"/api/teacher/assessments/{created['assessment_id']}/results",
                      headers=admin_headers).status_code == 403
    assert client.get("/api/assessments", headers=admin_headers).status_code == 403
    assert client.post(f"/api/assessments/{created['assessment_id']}/attempts",
                       headers=admin_headers).status_code == 403


# --- Exam-mode proctoring: events are append-only, server-derived -----------

def _start(client, headers, assessment_id):
    response = client.post(f"/api/assessments/{assessment_id}/attempts", headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["attempt_id"]


def test_events_recorded_with_server_count_and_dedupe(client, teacher, student, reference_data):
    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    _add_questions(client, headers, created["assessment_id"])
    _publish(client, headers, created["assessment_id"])
    attempt_id = _start(client, student["headers"], created["assessment_id"])

    posted = client.post(f"/api/assessments/attempts/{attempt_id}/events",
                         headers=student["headers"], json={"event_type": "TAB_SWITCH"})
    assert posted.status_code == 201, posted.text
    body = posted.json()
    assert body["duplicate"] is False and body["violation_count"] == 1
    assert body["violation_limit_reached"] is False

    # 2-second dedupe: a rapid repeat changes nothing (idempotent response).
    repeat = client.post(f"/api/assessments/attempts/{attempt_id}/events",
                         headers=student["headers"], json={"event_type": "TAB_SWITCH"})
    assert repeat.status_code == 201 and repeat.json()["duplicate"] is True
    assert repeat.json()["violation_count"] == 1

    # FOCUS_RETURN is informational: recorded, never counted.
    focus = client.post(f"/api/assessments/attempts/{attempt_id}/events",
                        headers=student["headers"], json={"event_type": "FOCUS_RETURN"})
    assert focus.status_code == 201 and focus.json()["violation_count"] == 1

    # Client-supplied count fields are ignored — the server re-derives from rows.
    forged = client.post(f"/api/assessments/attempts/{attempt_id}/events",
                         headers=student["headers"],
                         json={"event_type": "WINDOW_BLUR", "violation_count": 0})
    assert forged.status_code == 201 and forged.json()["violation_count"] == 2

    history = client.get(f"/api/assessments/attempts/{attempt_id}/events",
                         headers=student["headers"])
    assert history.status_code == 200
    snapshot = history.json()
    assert snapshot["violation_count"] == 2
    assert [row["event_type"] for row in snapshot["events"]] == [
        "TAB_SWITCH", "FOCUS_RETURN", "WINDOW_BLUR"]


def test_invalid_or_disabled_event_types_rejected(client, teacher, student, reference_data):
    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    _enroll(client, student["headers"], room)
    _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    response = client.post("/api/teacher/assessments", headers=headers, json={
        "title": "Silent Exam", "skill_id": reference_data["skill_ids"]["Python"],
        "classroom_id": room, "duration_minutes": 30, "passing_score": 60.0,
        "tab_switch_monitoring": False})
    assert response.status_code == 201, response.text
    quiet_id = response.json()["assessment_id"]
    _add_questions(client, headers, quiet_id)
    _publish(client, headers, quiet_id)

    quiet_attempt = _start(client, student["headers"], quiet_id)
    blocked = client.post(f"/api/assessments/attempts/{quiet_attempt}/events",
                          headers=student["headers"], json={"event_type": "TAB_SWITCH"})
    assert blocked.status_code == 409
    assert blocked.json()["error_code"] == "EVENT_TYPE_DISABLED"

    bad = client.post(f"/api/assessments/attempts/{quiet_attempt}/events",
                      headers=student["headers"], json={"event_type": "PASTE"})
    assert bad.status_code == 422


def test_violation_limit_flags_but_never_deletes_grade(client, teacher, student, reference_data):
    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    _enroll(client, student["headers"], room)
    response = client.post("/api/teacher/assessments", headers=headers, json={
        "title": "Strict Exam", "skill_id": reference_data["skill_ids"]["Python"],
        "classroom_id": room, "duration_minutes": 30, "passing_score": 60.0,
        "max_violations": 1})
    assert response.status_code == 201, response.text
    strict_id = response.json()["assessment_id"]
    questions = _add_questions(client, headers, strict_id)
    _publish(client, headers, strict_id)
    attempt_id = _start(client, student["headers"], strict_id)

    flagged = client.post(f"/api/assessments/attempts/{attempt_id}/events",
                          headers=student["headers"], json={"event_type": "FULLSCREEN_EXIT"})
    assert flagged.status_code == 201 and flagged.json()["violation_limit_reached"] is True

    # The attempt stays submittable and the automated grade survives the flag.
    answers = {"answers": [{"question_id": questions[0]["question_id"], "chosen_option": 1},
                           {"question_id": questions[1]["question_id"], "chosen_option": 1}]}
    submitted = client.post(f"/api/assessments/attempts/{attempt_id}/submit",
                            headers=student["headers"], json=answers)
    assert submitted.status_code == 200, submitted.text
    body = submitted.json()
    assert body["percentage"] == 100.0 and body["passed"] is True
    assert body["violation_count"] == 1 and body["violation_limit_reached"] is True

    result = client.get(f"/api/assessments/attempts/{attempt_id}", headers=student["headers"])
    assert result.json()["violation_limit_reached"] is True
    # Evidence still flows to the existing pipeline — the flag never blocks learning.
    results = client.get(f"/api/teacher/assessments/{strict_id}/results", headers=headers)
    assert results.json()["aggregates"]["total_violations"] == 1


def test_events_rejected_once_attempt_is_closed(client, teacher, student, reference_data):
    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    questions = _add_questions(client, headers, created["assessment_id"])
    _publish(client, headers, created["assessment_id"])
    attempt_id = _start(client, student["headers"], created["assessment_id"])
    client.post(f"/api/assessments/attempts/{attempt_id}/submit", headers=student["headers"],
                json={"answers": [{"question_id": questions[0]["question_id"],
                                   "chosen_option": 1}]})

    closed = client.post(f"/api/assessments/attempts/{attempt_id}/events",
                         headers=student["headers"], json={"event_type": "TAB_SWITCH"})
    assert closed.status_code == 409
    assert closed.json()["error_code"] == "ATTEMPT_NOT_ACTIVE"


def test_expired_attempt_finalizes_on_result_read_and_event_repeat_is_idempotent(
    client, teacher, student, reference_data
):
    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    questions = _add_questions(client, headers, created["assessment_id"])
    _publish(client, headers, created["assessment_id"])

    attempt_id = _start(client, student["headers"], created["assessment_id"])
    saved = client.put(
        f"/api/assessments/attempts/{attempt_id}/answers",
        headers=student["headers"],
        json={"answers": [
            {"question_id": questions[0]["question_id"], "chosen_option": 1},
            {"question_id": questions[1]["question_id"], "chosen_option": 0},
        ]},
    )
    assert saved.status_code == 200, saved.text

    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, attempt_id)
        assert attempt is not None
        attempt.deadline_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    result = client.get(f"/api/assessments/attempts/{attempt_id}", headers=student["headers"])
    assert result.status_code == 200, result.text
    payload = result.json()
    assert payload["status"] == "graded"
    assert payload["auto_submitted"] is True
    assert payload["percentage"] == 50.0
    assert [question["chosen_option"] for question in payload["questions"]] == ["1", "0"]

    expired = client.post(
        f"/api/assessments/attempts/{attempt_id}/events",
        headers=student["headers"],
        json={"event_type": "TAB_SWITCH"},
    )
    assert expired.status_code == 409, expired.text
    assert expired.json()["error_code"] == "ATTEMPT_NOT_ACTIVE"

    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, attempt_id)
        assert attempt is not None and attempt.status == "graded"
        evidence = db.scalar(select(SkillEvidence).where(
            SkillEvidence.student_id == attempt.student_id,
            SkillEvidence.skill_id == reference_data["skill_ids"]["Python"],
            SkillEvidence.source_table == "assessments",
            SkillEvidence.source_id == created["assessment_id"],
        ))
        assert evidence is not None


def test_expired_attempt_ignores_late_answers_and_preserves_grade(
    client, teacher, student, reference_data
):
    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    questions = _add_questions(client, headers, created["assessment_id"])
    _publish(client, headers, created["assessment_id"])

    attempt_id = _start(client, student["headers"], created["assessment_id"])
    save_before_deadline = client.put(
        f"/api/assessments/attempts/{attempt_id}/answers",
        headers=student["headers"],
        json={"answers": [{"question_id": questions[0]["question_id"], "chosen_option": 1}]},
    )
    assert save_before_deadline.status_code == 200, save_before_deadline.text

    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, attempt_id)
        assert attempt is not None
        attempt.deadline_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    late_answers = client.put(
        f"/api/assessments/attempts/{attempt_id}/answers",
        headers=student["headers"],
        json={"answers": [{"question_id": questions[0]["question_id"], "chosen_option": 0},
                          {"question_id": questions[1]["question_id"], "chosen_option": 1}]},
    )
    assert late_answers.status_code == 200, late_answers.text
    payload = late_answers.json()
    assert payload["status"] == "graded"
    assert payload["percentage"] == 50.0
    assert [question["chosen_option"] for question in payload["questions"]] == ["1", None]

    submit_late = client.post(
        f"/api/assessments/attempts/{attempt_id}/submit",
        headers=student["headers"],
        json={"answers": [{"question_id": questions[0]["question_id"], "chosen_option": 0}]},
    )
    assert submit_late.status_code == 409, submit_late.text
    assert submit_late.json()["error_code"] == "ATTEMPT_ALREADY_SUBMITTED"


def test_first_expired_submit_ignores_invalid_payload_and_records_evidence_once(
    client, teacher, student, reference_data
):
    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    questions = _add_questions(client, headers, created["assessment_id"])
    _publish(client, headers, created["assessment_id"])

    attempt_id = _start(client, student["headers"], created["assessment_id"])
    saved = client.put(
        f"/api/assessments/attempts/{attempt_id}/answers",
        headers=student["headers"],
        json={"answers": [{"question_id": questions[0]["question_id"], "chosen_option": 1}]},
    )
    assert saved.status_code == 200, saved.text

    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, attempt_id)
        assert attempt is not None
        attempt.deadline_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    submitted = client.post(
        f"/api/assessments/attempts/{attempt_id}/submit",
        headers=student["headers"],
        json={"answers": [{"question_id": 999999, "chosen_option": 1}]},
    )
    assert submitted.status_code == 200, submitted.text
    payload = submitted.json()
    assert payload["status"] == "graded"
    assert payload["auto_submitted"] is True
    assert payload["percentage"] == 50.0
    assert payload["questions"][0]["chosen_option"] == "1"
    assert payload["questions"][0]["is_correct"] is True
    assert payload["questions"][0]["marks_awarded"] == 5.0
    assert payload["questions"][1]["chosen_option"] is None

    duplicate = client.post(
        f"/api/assessments/attempts/{attempt_id}/submit",
        headers=student["headers"],
        json={"answers": [{"question_id": 999999, "chosen_option": 1}]},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error_code"] == "ATTEMPT_ALREADY_SUBMITTED"

    result = client.get(f"/api/assessments/attempts/{attempt_id}", headers=student["headers"])
    assert result.status_code == 200, result.text
    assert result.json()["percentage"] == payload["percentage"]
    assert result.json()["questions"][0]["chosen_option"] == "1"
    rejected_save = client.put(
        f"/api/assessments/attempts/{attempt_id}/answers",
        headers=student["headers"],
        json={"answers": [{"question_id": questions[0]["question_id"], "chosen_option": 0}]},
    )
    assert rejected_save.status_code == 409
    assert rejected_save.json()["error_code"] == "ATTEMPT_CLOSED"

    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, attempt_id)
        assert attempt is not None
        evidence = db.scalars(select(SkillEvidence).where(
            SkillEvidence.student_id == attempt.student_id,
            SkillEvidence.skill_id == reference_data["skill_ids"]["Python"],
            SkillEvidence.source_table == "assessments",
            SkillEvidence.source_id == created["assessment_id"],
        )).all()
        assert len(evidence) == 1


def test_starting_expired_attempt_grades_old_attempt_and_starts_new_one(
    client, teacher, student, reference_data
):
    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    questions = _add_questions(client, headers, created["assessment_id"])
    _publish(client, headers, created["assessment_id"])

    attempt_id = _start(client, student["headers"], created["assessment_id"])
    client.put(
        f"/api/assessments/attempts/{attempt_id}/answers",
        headers=student["headers"],
        json={"answers": [{"question_id": questions[0]["question_id"], "chosen_option": 1}]},
    )

    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, attempt_id)
        assert attempt is not None
        attempt.deadline_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    resumed = client.post(f"/api/assessments/{created['assessment_id']}/attempts",
                          headers=student["headers"])
    assert resumed.status_code == 201, resumed.text
    assert resumed.json()["attempt_id"] != attempt_id

    prior = client.get(f"/api/assessments/attempts/{attempt_id}", headers=student["headers"])
    assert prior.status_code == 200, prior.text
    assert prior.json()["status"] == "graded"
    assert prior.json()["auto_submitted"] is True


def test_teacher_can_read_attempt_events_for_owned_assessment(client, teacher, student,
                                                              reference_data):
    headers = teacher["headers"]
    room = _classroom_id(client, headers)
    _enroll(client, student["headers"], room)
    created = _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    _add_questions(client, headers, created["assessment_id"])
    _publish(client, headers, created["assessment_id"])
    attempt_id = _start(client, student["headers"], created["assessment_id"])
    client.post(f"/api/assessments/attempts/{attempt_id}/events",
                headers=student["headers"], json={"event_type": "WINDOW_BLUR", "detail": "alt-tab"})

    viewed = client.get(
        f"/api/teacher/assessments/{created['assessment_id']}/attempts/{attempt_id}/events",
        headers=headers)
    assert viewed.status_code == 200, viewed.text
    payload = viewed.json()
    assert payload["violation_count"] == 1 and payload["violation_limit_reached"] is False
    assert payload["events"][0]["event_type"] == "WINDOW_BLUR"

    # An attempt from a different assessment is out of scope even for the owner.
    other = _make_assessment(client, headers, reference_data["skill_ids"]["Python"], room)
    mismatch = client.get(
        f"/api/teacher/assessments/{other['assessment_id']}/attempts/{attempt_id}/events",
        headers=headers)
    assert mismatch.status_code == 404
