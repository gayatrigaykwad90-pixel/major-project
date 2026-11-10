"""Teacher assessments: creation, deterministic grading, and skill validation.

Grading is pure arithmetic (``app.algorithms.assessment_grading``) — no ML and
no LLM. A graded attempt becomes *evidence* through the existing
``SkillEvidence`` → ``StudentSkill`` pipeline, so gap analysis, readiness,
recommendations and Learn First pick the result up automatically.
"""
import statistics
from datetime import datetime, timedelta, timezone

from fastapi import status
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.algorithms.assessment_grading import difficulty_breakdown, grade
from app.core.exceptions import APIError, forbidden, not_found
from app.database import is_sqlite
from app.graph.graph_builder import sync_student_skills
from app.models.assessment import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentAttemptCount,
    AssessmentEvent,
    AssessmentQuestion,
)
from app.models.classroom import Classroom
from app.models.enrollment import EnrollmentRequest
from app.models.skill import Skill
from app.models.student import StudentProfile
from app.models.student_skill import SkillEvidence
from app.models.user import User
from app.services.learning_path_service import learning_path
from app.services.profile_service import get_profile
from app.services.skill_service import rebuild_student_skills


def _conflict(detail: str, error_code: str) -> APIError:
    return APIError(status.HTTP_409_CONFLICT, detail, error_code)


def _aware(value: datetime | None) -> datetime | None:
    """SQLite hands back naive datetimes; normalise to UTC for comparisons."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _is_expired(attempt: AssessmentAttempt) -> bool:
    deadline = _aware(attempt.deadline_at)
    return deadline is not None and datetime.now(timezone.utc) > deadline


def _expire_attempt(db: Session, attempt: AssessmentAttempt, *,
                   assessment: Assessment | None = None,
                   profile: StudentProfile | None = None,
                   questions: list[AssessmentQuestion] | None = None) -> bool:
    """Finalize an expired attempt once, together with its evidence pipeline.

    Repeated calls are safe: an already-graded attempt is left untouched and no
    duplicate evidence rows or score records are created.
    """
    if attempt.status == "graded":
        return False
    if assessment is None:
        assessment = db.get(Assessment, attempt.assessment_id)
    if assessment is None:
        raise not_found("Assessment")
    if questions is None:
        questions = _questions(db, assessment.id)
    if profile is None:
        profile = db.get(StudentProfile, attempt.student_id)
    if profile is not None:
        _finalize(db, attempt, questions, assessment, auto_submitted=True)
        record_assessment_evidence(db, profile, assessment)
    else:
        _finalize(db, attempt, questions, assessment, auto_submitted=True)
    return True

def _get_submitted_attempt_count_lock(db, assessment_id, student_id):
    """Return the locked row for the submitted attempt count.

    Ensures a row exists and acquires a SELECT FOR UPDATE lock.
    PostgreSQL honors the row lock. SQLite ignores SELECT FOR UPDATE and
    serializes these write transactions at the database level instead.
    The caller is responsible for calling db.flush() after this if needed.
    """
    # Insert if missing, then lock.
    if is_sqlite:
        db.execute(
            text(
                "INSERT OR IGNORE INTO assessment_attempt_counts "
                "(assessment_id, student_id, submitted_attempt_count) "
                "VALUES (:a, :s, 0)"
            ),
            {"a": assessment_id, "s": student_id},
        )
    else:
        db.execute(
            text(
                "INSERT INTO assessment_attempt_counts "
                "(assessment_id, student_id, submitted_attempt_count) "
                "VALUES (:a, :s, 0) "
                "ON CONFLICT (assessment_id, student_id) DO NOTHING"
            ),
            {"a": assessment_id, "s": student_id},
        )

    return (
        db.query(AssessmentAttemptCount)
        .filter(
            AssessmentAttemptCount.assessment_id == assessment_id,
            AssessmentAttemptCount.student_id == student_id,
        )
        .with_for_update()
        .first()
    )


def _check_attempt_limit(db, assessment_id: int, student_id: int) -> None:
    """Raise if the student already has 8 submitted attempts.

    Calls _get_submitted_attempt_count_lock, which inserts-if-missing and
    uses PostgreSQL row locking. SQLite does not provide that row-level lock;
    its concurrent behavior depends on SQLite's write-transaction locking.
    """
    row = _get_submitted_attempt_count_lock(db, assessment_id, student_id)
    if row is None:
        # Should not happen after INSERT OR IGNORE / ON CONFLICT above.
        raise _conflict(
            "Maximum of 8 submitted attempts reached for this assessment.",
            "ATTEMPT_LIMIT_REACHED",
        )
    if row.submitted_attempt_count >= 8:
        raise _conflict(
            "Maximum of 8 submitted attempts reached for this assessment.",
            "ATTEMPT_LIMIT_REACHED",
        )


def _increment_submitted_attempt_count(db, assessment_id: int, student_id: int) -> int:
    """Atomically increment the submitted attempt count, enforcing the
    8‑attempt limit. Returns the new count.

    The count is checked and incremented within the same transaction. On
    PostgreSQL, SELECT FOR UPDATE serializes increments for this counter row.
    SQLite ignores that clause and relies on its coarser write locking.

    Only finalized (graded) attempts increment the counter; in-progress attempts
    do not count.
    """
    # Ensure the counter row exists and acquire a row lock.
    row = _get_submitted_attempt_count_lock(db, assessment_id, student_id)

    if row is None:
        # Should not happen after INSERT OR IGNORE / ON CONFLICT above.
        raise _conflict(
            "Maximum of 8 submitted attempts reached for this assessment.",
            "ATTEMPT_LIMIT_REACHED",
        )

    if row.submitted_attempt_count >= 8:
        raise _conflict(
            "Maximum of 8 submitted attempts reached for this assessment.",
            "ATTEMPT_LIMIT_REACHED",
        )

    # Increment within the transaction holding the relevant database lock.
    row.submitted_attempt_count += 1
    db.flush()
    return row.submitted_attempt_count


def effective_percentage(attempt: AssessmentAttempt) -> float:
    """Teacher override wins when present; the automated score stays stored."""
    if attempt.override_percentage is not None:
        return round(float(attempt.override_percentage), 2)
    return round(float(attempt.percentage), 2)


# --------------------------------------------------------------------------
# Teacher scope — everything keyed to classrooms this teacher actually owns.
# --------------------------------------------------------------------------

def _owned_assessment(db: Session, teacher_id: int, assessment_id: int) -> Assessment:
    assessment = db.scalar(
        select(Assessment)
        .join(Classroom, Classroom.id == Assessment.classroom_id)
        .where(Assessment.id == assessment_id, Classroom.teacher_user_id == teacher_id)
    )
    if assessment is None:
        raise not_found("Assessment")
    return assessment


def _validate_references(db: Session, *, skill_id: int, career_id: int | None,
                         classroom_id: int | None, teacher_id: int | None) -> None:
    if db.get(Skill, skill_id) is None:
        raise not_found("Skill")
    if career_id is not None:
        from app.models.career import CareerRole
        if db.get(CareerRole, career_id) is None:
            raise not_found("Career")
    if classroom_id is not None and teacher_id is not None:
        room = db.scalar(select(Classroom).where(
            Classroom.id == classroom_id, Classroom.teacher_user_id == teacher_id))
        if room is None:
            raise not_found("Classroom")


def list_teacher_assessments(db: Session, teacher_id: int) -> list[dict]:
    rows = db.execute(
        select(Assessment, Skill.name, Classroom.name, User.full_name,
               func.count(func.distinct(AssessmentAttempt.id)))
        .join(Skill, Skill.id == Assessment.skill_id)
        .join(Classroom, Classroom.id == Assessment.classroom_id)
        .join(User, User.id == Assessment.created_by)
        .outerjoin(AssessmentAttempt, AssessmentAttempt.assessment_id == Assessment.id)
        .where(Classroom.teacher_user_id == teacher_id)
        .group_by(Assessment.id, Skill.name, Classroom.name, User.full_name)
        .order_by(Assessment.updated_at.desc(), Assessment.id.desc())
    ).all()
    return [_teacher_row(db, assessment, skill, room, creator, attempts)
            for assessment, skill, room, creator, attempts in rows]


def _policy(assessment: Assessment) -> dict:
    """Teacher-configured exam-mode policy; the server enforces every field."""
    return {
        "fullscreen_required": bool(assessment.fullscreen_required),
        "tab_switch_monitoring": bool(assessment.tab_switch_monitoring),
        "max_violations": assessment.max_violations,
    }


def _violation_count(db: Session, attempt_id: int) -> int:
    """Authoritative violation total, derived from persisted event rows.

    ``FOCUS_RETURN`` is informational only — it never counts as a violation.
    """
    return db.scalar(select(func.count(AssessmentEvent.id)).where(
        AssessmentEvent.attempt_id == attempt_id,
        AssessmentEvent.event_type != "FOCUS_RETURN")) or 0


def _event_rows(db: Session, attempt_id: int) -> list[dict]:
    """Ordered proctoring history for one attempt (teacher-owned views only)."""
    rows = db.scalars(select(AssessmentEvent).where(
        AssessmentEvent.attempt_id == attempt_id
    ).order_by(AssessmentEvent.occurred_at, AssessmentEvent.id)).all()
    return [{"id": row.id, "attempt_id": row.attempt_id, "event_type": row.event_type,
             "occurred_at": row.occurred_at} for row in rows]


def _teacher_row(db: Session, assessment: Assessment, skill_name: str,
                 classroom_name: str, creator: str, attempts: int) -> dict:
    question_count = db.scalar(select(func.count(AssessmentQuestion.id)).where(
        AssessmentQuestion.assessment_id == assessment.id)) or 0
    return {
        "assessment_id": assessment.id,
        "title": assessment.title,
        "description": assessment.description,
        "skill_id": assessment.skill_id,
        "skill_name": skill_name,
        "career_id": assessment.career_id,
        "classroom_id": assessment.classroom_id,
        "classroom_name": classroom_name,
        "duration_minutes": assessment.duration_minutes,
        "passing_score": assessment.passing_score,
        "status": assessment.status,
        "exam_policy": _policy(assessment),
        "created_by": assessment.created_by,
        "created_by_name": creator,
        "question_count": question_count,
        "attempt_count": attempts,
        "created_at": assessment.created_at,
        "updated_at": assessment.updated_at,
    }


def create_assessment(db: Session, teacher_id: int, payload: dict) -> dict:
    _validate_references(db, skill_id=payload["skill_id"], career_id=payload.get("career_id"),
                         classroom_id=payload["classroom_id"], teacher_id=teacher_id)
    assessment = Assessment(
        title=payload["title"], description=payload.get("description"),
        skill_id=payload["skill_id"], career_id=payload.get("career_id"),
        classroom_id=payload["classroom_id"], duration_minutes=payload.get("duration_minutes"),
        passing_score=payload.get("passing_score", 60.0),
        fullscreen_required=payload.get("fullscreen_required", True),
        tab_switch_monitoring=payload.get("tab_switch_monitoring", True),
        max_violations=payload.get("max_violations"), status="draft", created_by=teacher_id,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return get_teacher_assessment(db, teacher_id, assessment.id)


def get_teacher_assessment(db: Session, teacher_id: int, assessment_id: int) -> dict:
    assessment = _owned_assessment(db, teacher_id, assessment_id)
    skill = db.get(Skill, assessment.skill_id)
    room = db.get(Classroom, assessment.classroom_id)
    creator = db.get(User, assessment.created_by)
    attempts = db.scalar(select(func.count(func.distinct(AssessmentAttempt.id))).where(
        AssessmentAttempt.assessment_id == assessment.id)) or 0
    row = _teacher_row(db, assessment, skill.name if skill else "Unknown",
                       room.name if room else "Unknown",
                       creator.full_name if creator else "Unknown", attempts)
    questions = db.scalars(select(AssessmentQuestion)
                           .where(AssessmentQuestion.assessment_id == assessment.id)
                           .order_by(AssessmentQuestion.position, AssessmentQuestion.id)).all()
    row["questions"] = [_question_payload(q, include_answer=True) for q in questions]
    return row


def _question_payload(question: AssessmentQuestion, *, include_answer: bool) -> dict:
    data = {
        "question_id": question.id,
        "question_type": question.question_type,
        "prompt": question.prompt,
        "options": list(question.options or []),
        "difficulty": question.difficulty,
        "marks": question.marks,
        "position": question.position,
    }
    if include_answer:
        data["correct_option"] = question.correct_option
        data["explanation"] = question.explanation
    return data


def update_assessment(db: Session, teacher_id: int, assessment_id: int, payload: dict) -> dict:
    assessment = _owned_assessment(db, teacher_id, assessment_id)
    has_attempts = db.scalar(select(AssessmentAttempt.id).where(
        AssessmentAttempt.assessment_id == assessment.id).limit(1)) is not None
    if has_attempts and any(
        payload.get(field) is not None
        for field in ("skill_id", "classroom_id", "passing_score", "duration_minutes")
    ):
        raise _conflict(
            "Assessment has attempts; skill, classroom, duration and passing score are locked.",
            "ATTEMPTS_EXIST",
        )
    _validate_references(
        db,
        skill_id=payload.get("skill_id") or assessment.skill_id,
        career_id=(payload["career_id"] if "career_id" in payload else assessment.career_id),
        classroom_id=payload.get("classroom_id") or assessment.classroom_id,
        teacher_id=teacher_id,
    )
    for field in ("title", "description", "duration_minutes", "passing_score",
                  "fullscreen_required", "tab_switch_monitoring", "max_violations"):
        if payload.get(field) is not None:
            setattr(assessment, field, payload[field])
    if payload.get("skill_id") is not None:
        assessment.skill_id = payload["skill_id"]
    if payload.get("classroom_id") is not None:
        assessment.classroom_id = payload["classroom_id"]
    if "career_id" in payload:
        assessment.career_id = payload["career_id"]
    db.commit()
    return get_teacher_assessment(db, teacher_id, assessment.id)


def add_question(db: Session, teacher_id: int, assessment_id: int, payload: dict) -> dict:
    assessment = _owned_assessment(db, teacher_id, assessment_id)
    if assessment.status != "draft":
        raise _conflict("Unpublish the assessment before changing its questions.",
                        "ASSESSMENT_PUBLISHED")
    next_position = (db.scalar(select(func.max(AssessmentQuestion.position)).where(
        AssessmentQuestion.assessment_id == assessment.id)) or 0) + 1
    question = AssessmentQuestion(
        assessment_id=assessment.id, question_type=payload["question_type"],
        prompt=payload["prompt"], options=payload["options"],
        correct_option=payload["correct_option"], difficulty=payload["difficulty"],
        marks=payload["marks"], explanation=payload.get("explanation"),
        position=next_position,
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    return _question_payload(question, include_answer=True)


def remove_question(db: Session, teacher_id: int, assessment_id: int, question_id: int) -> None:
    assessment = _owned_assessment(db, teacher_id, assessment_id)
    if assessment.status != "draft":
        raise _conflict("Unpublish the assessment before changing its questions.",
                        "ASSESSMENT_PUBLISHED")
    question = db.scalar(select(AssessmentQuestion).where(
        AssessmentQuestion.id == question_id,
        AssessmentQuestion.assessment_id == assessment.id))
    if question is None:
        raise not_found("Question")
    db.delete(question)
    db.commit()


def set_published(db: Session, teacher_id: int, assessment_id: int, publish: bool) -> dict:
    assessment = _owned_assessment(db, teacher_id, assessment_id)
    if publish:
        count = db.scalar(select(func.count(AssessmentQuestion.id)).where(
            AssessmentQuestion.assessment_id == assessment.id)) or 0
        if count == 0:
            raise _conflict("Add at least one question before publishing.", "NO_QUESTIONS")
        assessment.status = "published"
    else:
        assessment.status = "draft"
    db.commit()
    return get_teacher_assessment(db, teacher_id, assessment.id)


# --------------------------------------------------------------------------
# Student view — only published assessments assigned to the enrolled classroom.
# --------------------------------------------------------------------------

def _student_profile(db: Session, user_id: int) -> StudentProfile:
    profile = get_profile(db, user_id)
    _assert_enrollment(db, profile, profile.classroom_id)
    return profile


def _assert_enrollment(db: Session, profile: StudentProfile, classroom_id: int | None) -> None:
    if classroom_id is None or profile.classroom_id != classroom_id or not db.scalar(
        select(EnrollmentRequest.id).where(
            EnrollmentRequest.student_id == profile.id,
            EnrollmentRequest.classroom_id == classroom_id,
            EnrollmentRequest.status == "approved",
        )
    ):
        raise forbidden("An approved enrollment matching your classroom assignment is required.")


def list_student_assessments(db: Session, user_id: int) -> list[dict]:
    profile = _student_profile(db, user_id)
    rows = db.execute(
        select(Assessment, Skill.name, User.full_name)
        .join(Skill, Skill.id == Assessment.skill_id)
        .join(User, User.id == Assessment.created_by)
        .where(Assessment.classroom_id == profile.classroom_id,
               Assessment.status == "published")
        .order_by(Assessment.title)
    ).all()
    result = []
    for assessment, skill_name, teacher_name in rows:
        attempts = db.scalars(select(AssessmentAttempt)
                              .where(AssessmentAttempt.assessment_id == assessment.id,
                                     AssessmentAttempt.student_id == profile.id)
                              .order_by(AssessmentAttempt.attempt_number)).all()
        graded = [attempt for attempt in attempts if attempt.status == "graded"]
        result.append({
            "assessment_id": assessment.id,
            "title": assessment.title,
            "description": assessment.description,
            "skill_id": assessment.skill_id,
            "skill_name": skill_name,
            "teacher_name": teacher_name,
            "duration_minutes": assessment.duration_minutes,
            "passing_score": assessment.passing_score,
            "exam_policy": _policy(assessment),
            "question_count": db.scalar(select(func.count(AssessmentQuestion.id)).where(
                AssessmentQuestion.assessment_id == assessment.id)) or 0,
            "attempt_count": len(attempts),
            "best_percentage": max((effective_percentage(a) for a in graded), default=None),
            "has_in_progress": any(a.status == "in_progress" for a in attempts),
            "improvement": _improvement(graded),
        })
    return result


def _improvement(graded: list[AssessmentAttempt]) -> float | None:
    """Latest minus first graded percentage — an activity signal, not effort."""
    if len(graded) < 2:
        return None
    ordered = sorted(graded, key=lambda attempt: attempt.attempt_number)
    return round(effective_percentage(ordered[-1]) - effective_percentage(ordered[0]), 2)


def _published_assessment(db: Session, profile: StudentProfile, assessment_id: int) -> Assessment:
    assessment = db.scalar(select(Assessment).where(
        Assessment.id == assessment_id, Assessment.classroom_id == profile.classroom_id,
        Assessment.status == "published"))
    if assessment is None:
        raise not_found("Assessment")
    return assessment


def _questions(db: Session, assessment_id: int) -> list[AssessmentQuestion]:
    return db.scalars(select(AssessmentQuestion)
                      .where(AssessmentQuestion.assessment_id == assessment_id)
                      .order_by(AssessmentQuestion.position, AssessmentQuestion.id)).all()


def _attempt_payload(db: Session, attempt: AssessmentAttempt, assessment: Assessment,
                     questions: list[AssessmentQuestion],
                     answers: dict[int, AssessmentAnswer], *,
                     include_keys: bool) -> dict:
    """Student view of an attempt. Answer keys are included only after grading."""
    graded = attempt.status == "graded"
    question_rows = []
    for question in questions:
        saved = answers.get(question.id)
        row = _question_payload(question, include_answer=graded or include_keys)
        row["chosen_option"] = saved.answer if saved and saved.answer is not None else None
        if graded and saved is not None:
            row["is_correct"] = saved.is_correct
            row["marks_awarded"] = saved.marks_awarded
        question_rows.append(row)
    violations = _violation_count(db, attempt.id)
    return {
        "attempt_id": attempt.id,
        "assessment_id": attempt.assessment_id,
        "title": assessment.title,
        "skill_id": assessment.skill_id,
        "passing_score": assessment.passing_score,
        "exam_policy": _policy(assessment),
        "attempt_number": attempt.attempt_number,
        "status": attempt.status,
        "started_at": attempt.started_at,
        "deadline_at": attempt.deadline_at,
        "submitted_at": attempt.submitted_at,
        "auto_submitted": attempt.auto_submitted,
        "raw_score": attempt.raw_score,
        "max_score": attempt.max_score,
        "percentage": attempt.percentage,
        "passed": attempt.passed,
        "override_percentage": attempt.override_percentage,
        "violation_count": violations,
        "violation_limit_reached": _limit_reached(assessment, violations),
        "questions": question_rows,
    }


def start_attempt(db: Session, user_id: int, assessment_id: int) -> dict:
    profile = _student_profile(db, user_id)
    assessment = _published_assessment(db, profile, assessment_id)
    questions = _questions(db, assessment.id)
    if not questions:
        raise _conflict("This assessment has no questions yet.", "NO_QUESTIONS")
    open_attempt = db.scalar(select(AssessmentAttempt).where(
        AssessmentAttempt.assessment_id == assessment.id,
        AssessmentAttempt.student_id == profile.id,
        AssessmentAttempt.status == "in_progress"))
    if open_attempt is not None and not _is_expired(open_attempt):
        answers = _answers_for(db, open_attempt.id)
        return _attempt_payload(db, open_attempt, assessment, questions, answers, include_keys=False)
    if open_attempt is not None:  # expired while unsubmitted — grade what was saved
        _expire_attempt(db, open_attempt, assessment=assessment, profile=profile, questions=questions)

    # Enforce the 8-submitted-attempt cap before allowing a new attempt.
    _check_attempt_limit(db, assessment.id, profile.id)
    next_number = (db.scalar(select(func.max(AssessmentAttempt.attempt_number)).where(
        AssessmentAttempt.assessment_id == assessment.id,
        AssessmentAttempt.student_id == profile.id)) or 0) + 1
    attempt = AssessmentAttempt(assessment_id=assessment.id, student_id=profile.id,
                                attempt_number=next_number, status="in_progress")
    if assessment.duration_minutes:
        attempt.deadline_at = datetime.now(timezone.utc) + timedelta(
            minutes=assessment.duration_minutes)
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return _attempt_payload(db, attempt, assessment, questions, {}, include_keys=False)


def _answers_for(db: Session, attempt_id: int) -> dict[int, AssessmentAnswer]:
    return {row.question_id: row for row in db.scalars(
        select(AssessmentAnswer).where(AssessmentAnswer.attempt_id == attempt_id))}


def _owned_attempt(db: Session, user_id: int, attempt_id: int) -> tuple[StudentProfile, AssessmentAttempt]:
    profile = get_profile(db, user_id)
    attempt = db.scalar(select(AssessmentAttempt)
                        .where(AssessmentAttempt.id == attempt_id,
                               AssessmentAttempt.student_id == profile.id))
    if attempt is None:
        raise not_found("Attempt")
    assessment = db.get(Assessment, attempt.assessment_id)
    _assert_enrollment(db, profile, assessment.classroom_id if assessment else None)
    return profile, attempt


def _store_answers(db: Session, attempt: AssessmentAttempt,
                   answers: list[dict]) -> dict[int, AssessmentAnswer]:
    stored = _answers_for(db, attempt.id)
    for entry in answers:
        stored[entry["question_id"]] = AssessmentAnswer(
            attempt_id=attempt.id, question_id=entry["question_id"],
            answer=str(entry["chosen_option"]),
        )
    return stored


def _validate_answer_keys(questions: list[AssessmentQuestion], answers: list[dict]) -> None:
    """Reject answers that reference a foreign question or an out-of-range option."""
    by_id = {question.id: question for question in questions}
    for entry in answers:
        question = by_id.get(entry["question_id"])
        if question is None:
            raise not_found("Question")
        if entry["chosen_option"] >= len(question.options or []):
            raise APIError(status.HTTP_422_UNPROCESSABLE_ENTITY,
                           "chosen_option is out of range for this question", "INVALID_ANSWER")


def _upsert_answers(db: Session, attempt: AssessmentAttempt,
                    answers: list[dict], valid_ids: set[int]) -> dict[int, AssessmentAnswer]:
    stored = _answers_for(db, attempt.id)
    for entry in answers:
        if entry["question_id"] not in valid_ids:
            continue
        row = stored.get(entry["question_id"])
        if row is None:
            row = AssessmentAnswer(attempt_id=attempt.id, question_id=entry["question_id"],
                                   answer=str(entry["chosen_option"]))
            stored[entry["question_id"]] = row
        else:
            row.answer = str(entry["chosen_option"])
        db.add(row)
    db.flush()
    return stored


def _finalize(db: Session, attempt: AssessmentAttempt, questions: list[AssessmentQuestion],
              assessment: Assessment, *, auto_submitted: bool,
              stored: dict[int, AssessmentAnswer] | None = None) -> dict:
    """Grade the persisted answers and stamp the attempt — deterministic, server-side."""
    stored = stored if stored is not None else _answers_for(db, attempt.id)
    submitted = {qid: int(row.answer) for qid, row in stored.items()
                 if row.answer is not None and row.answer.lstrip("-").isdigit()}
    verdict = grade(
        [{"id": q.id, "correct_option": q.correct_option, "marks": q.marks,
          "difficulty": q.difficulty} for q in questions],
        submitted, assessment.passing_score,
    )
    by_result = {row["question_id"]: row for row in verdict["results"]}
    for row in stored.values():
        result = by_result.get(row.question_id)
        if result is not None:
            row.is_correct = result["is_correct"]
            row.marks_awarded = result["marks_awarded"]
            db.add(row)
    attempt.status = "graded"
    # Increment the submitted attempt count (with row locking).
    _increment_submitted_attempt_count(db, assessment.id, attempt.student_id)
    attempt.auto_submitted = auto_submitted
    attempt.submitted_at = datetime.now(timezone.utc)
    attempt.raw_score = verdict["raw_score"]
    attempt.max_score = verdict["max_score"]
    attempt.percentage = verdict["percentage"]
    attempt.passed = verdict["passed"]
    db.flush()
    return verdict


def record_assessment_evidence(db: Session, profile: StudentProfile,
                               assessment: Assessment) -> float:
    """Fold graded attempts into the existing evidence pipeline.

    One ``SkillEvidence`` row per (student, assessment): source_table
    ``assessments``, source_id = assessment id, strength = best effective
    percentage / 100. Retakes *raise* the row's strength — they never stack
    into multiple rows, so repeating a test cannot inflate proficiency.
    """
    attempts = db.scalars(select(AssessmentAttempt).where(
        AssessmentAttempt.assessment_id == assessment.id,
        AssessmentAttempt.student_id == profile.id,
        AssessmentAttempt.status == "graded")).all()
    best = max((effective_percentage(attempt) for attempt in attempts), default=0.0)
    if best <= 0:
        db.commit()  # still commit the graded attempt; just no evidence row
        return 0.0  # nothing demonstrated → no evidence row, no status change
    strength = round(min(100.0, best) / 100.0, 4)
    evidence = db.scalar(select(SkillEvidence).where(
        SkillEvidence.student_id == profile.id,
        SkillEvidence.skill_id == assessment.skill_id,
        SkillEvidence.source_table == "assessments",
        SkillEvidence.source_id == assessment.id))
    if evidence is None:
        db.add(SkillEvidence(student_id=profile.id, skill_id=assessment.skill_id,
                             source_table="assessments", source_id=assessment.id,
                             strength=strength))
    elif strength > evidence.strength:
        evidence.strength = strength
    db.flush()
    rebuild_student_skills(db, profile.id)
    db.commit()
    sync_student_skills(db, profile.id)
    return strength


def save_answers(db: Session, user_id: int, attempt_id: int, answers: list[dict]) -> dict:
    """Persist in-progress answers so a refresh or crash loses nothing."""
    profile, attempt = _owned_attempt(db, user_id, attempt_id)
    if attempt.status != "in_progress":
        raise _conflict("This attempt has already been submitted.", "ATTEMPT_CLOSED")
    assessment = db.get(Assessment, attempt.assessment_id)
    questions = _questions(db, assessment.id)
    if _is_expired(attempt):  # timer ran out mid-save: grade what is on disk
        _expire_attempt(db, attempt, assessment=assessment, profile=profile, questions=questions)
        return _attempt_payload(db, attempt, assessment, questions, _answers_for(db, attempt.id),
                                include_keys=True)
    _validate_answer_keys(questions, answers)
    _upsert_answers(db, attempt, answers, {question.id for question in questions})
    db.commit()
    return _attempt_payload(db, attempt, assessment, questions, _answers_for(db, attempt.id),
                            include_keys=False)


def record_attempt_event(db: Session, user_id: int, attempt_id: int, event_type: str,
                         detail: str | None = None) -> dict:
    """Persist one exam-mode signal against the student's own live attempt.

    Security boundary (Part 2): the attempt is re-derived from the session
    token every call — ownership, attempt status, classroom assignment and the
    server timestamp are never taken from the client. The response count is
    re-derived from all persisted rows, so forging or omitting a
    ``violation_count`` field changes nothing. Reaching ``max_violations``
    flags the attempt (``violation_limit_reached=True``) but never deletes
    answers, events, or the automated grade.
    """
    profile, attempt = _owned_attempt(db, user_id, attempt_id)
    assessment = db.get(Assessment, attempt.assessment_id)
    if assessment is None or assessment.status != "published":
        raise not_found("Assessment")
    if profile.classroom_id != assessment.classroom_id:
        raise not_found("Assessment")
    if attempt.status != "in_progress":
        raise _conflict("Attempt is already closed.", "ATTEMPT_NOT_ACTIVE")
    if _is_expired(attempt):
        _expire_attempt(db, attempt, assessment=assessment, profile=profile)
        raise _conflict("Attempt time has expired.", "ATTEMPT_EXPIRED")
    if assessment.tab_switch_monitoring is False and event_type in {"TAB_SWITCH", "WINDOW_BLUR"}:
        raise _conflict("Tab monitoring is disabled for this assessment.", "EVENT_TYPE_DISABLED")
    from app.schemas.assessment import EVENT_TYPES
    if event_type not in EVENT_TYPES:
        raise APIError(status.HTTP_422_UNPROCESSABLE_ENTITY,
                       f"event_type must be one of {sorted(EVENT_TYPES)}", "INVALID_EVENT_TYPE")
    now = datetime.now(timezone.utc)
    recent = db.scalar(select(AssessmentEvent.id).where(
        AssessmentEvent.attempt_id == attempt.id, AssessmentEvent.event_type == event_type,
        AssessmentEvent.occurred_at >= now - timedelta(seconds=2)))
    if recent is not None:
        total = _violation_count(db, attempt.id)
        return {"event_id": recent, "event_type": event_type,
                "occurred_at": db.get(AssessmentEvent, recent).occurred_at,
                "violation_count": total,
                "violation_limit_reached": _limit_reached(assessment, total),
                "duplicate": True}
    event = AssessmentEvent(attempt_id=attempt.id, event_type=event_type,
                            detail=(detail or "").strip()[:255] or None)
    db.add(event)
    db.flush()
    total = _violation_count(db, attempt.id)
    db.commit()
    db.refresh(event)
    return {"event_id": event.id, "event_type": event.event_type,
            "occurred_at": event.occurred_at,
            "violation_count": total,
            "violation_limit_reached": _limit_reached(assessment, total),
            "duplicate": False}


def _limit_reached(assessment: Assessment, violation_count: int) -> bool:
    return (assessment.max_violations is not None
            and violation_count >= assessment.max_violations)


def attempt_events(db: Session, user_id: int, attempt_id: int) -> dict:
    """The student's own event history plus the authoritative count."""
    _, attempt = _owned_attempt(db, user_id, attempt_id)
    assessment = db.get(Assessment, attempt.assessment_id)
    if attempt.status == "in_progress" and _is_expired(attempt):
        _expire_attempt(db, attempt, assessment=assessment)
    total = _violation_count(db, attempt.id)
    return {"attempt_id": attempt.id, "violation_count": total,
            "violation_limit_reached": _limit_reached(assessment, total) if assessment else False,
            "events": _event_rows(db, attempt.id)}


def submit_attempt(db: Session, user_id: int, attempt_id: int, answers: list[dict]) -> dict:
    """Grade on the server in one transaction: answers → score → skill evidence."""
    profile, attempt = _owned_attempt(db, user_id, attempt_id)
    assessment = db.get(Assessment, attempt.assessment_id)
    questions = _questions(db, assessment.id)
    if attempt.status == "graded":  # duplicate submit: canonical conflict, never re-graded
        raise _conflict("This attempt has already been submitted.",
                        "ATTEMPT_ALREADY_SUBMITTED")
    expired = _is_expired(attempt)
    if expired:
        _expire_attempt(db, attempt, assessment=assessment, profile=profile, questions=questions)
        return _attempt_payload(db, attempt, assessment, questions, _answers_for(db, attempt.id),
                                include_keys=True)
    _validate_answer_keys(questions, answers)
    _upsert_answers(db, attempt, answers, {question.id for question in questions})
    _finalize(db, attempt, questions, assessment, auto_submitted=False)
    record_assessment_evidence(db, profile, assessment)
    return _attempt_payload(db, attempt, assessment, questions, _answers_for(db, attempt.id),
                            include_keys=True)


# --------------------------------------------------------------------------
# Results: student feedback (deterministic) and teacher analytics.
# --------------------------------------------------------------------------

def get_attempt_result(db: Session, user_id: int, attempt_id: int) -> dict:
    """Student feedback for one attempt: scores, breakdown, and next step.

    The recommended next step comes from the existing deterministic
    learning-path engine — never from an LLM.
    """
    profile, attempt = _owned_attempt(db, user_id, attempt_id)
    assessment = db.get(Assessment, attempt.assessment_id)
    if attempt.status == "in_progress" and _is_expired(attempt):
        _expire_attempt(db, attempt, assessment=assessment, profile=profile)
    questions = _questions(db, assessment.id)
    payload = _attempt_payload(db, attempt, assessment, questions, _answers_for(db, attempt.id),
                               include_keys=True)
    skill = db.get(Skill, assessment.skill_id)
    question_dicts = [{"id": q.id, "correct_option": q.correct_option,
                       "marks": q.marks, "difficulty": q.difficulty} for q in questions]
    stored = _answers_for(db, attempt.id)
    submitted = {qid: int(row.answer) for qid, row in stored.items()
                 if row.answer is not None and row.answer.lstrip("-").isdigit()}
    if attempt.status == "graded":
        verdict = grade(question_dicts, submitted, assessment.passing_score)
        payload["difficulty_breakdown"] = difficulty_breakdown(question_dicts, verdict["results"])
        payload["questions_missed"] = [
            row["question_id"] for row in verdict["results"] if not row["is_correct"]
        ]
    graded_attempts = db.scalars(
        select(AssessmentAttempt).where(
            AssessmentAttempt.assessment_id == assessment.id,
            AssessmentAttempt.student_id == profile.id,
            AssessmentAttempt.status == "graded",
        ).order_by(AssessmentAttempt.attempt_number)
    ).all()
    payload["skill_name"] = skill.name if skill else "Unknown"
    payload["attempt_count"] = len(graded_attempts)
    payload["improvement"] = _improvement(list(graded_attempts))
    payload["next_step"] = _next_learning_step(db, user_id)
    return payload


def _next_learning_step(db: Session, user_id: int) -> dict | None:
    """Top of the existing deterministic learning path (the 'Learn First' item)."""
    try:
        path = learning_path(db, user_id, limit=1)
    except Exception:  # no profile/career edge cases are not errors here
        return None
    if not path:
        return None
    first = path[0]
    return {"skill_id": first["skill_id"], "skill_name": first["skill_name"],
            "reason": first.get("reason", "Highest-priority unmet requirement"),
            "priority": first.get("priority")}


def assessment_results(db: Session, teacher_id: int, assessment_id: int) -> dict:
    """Per-student results plus aggregates — only for the owned classroom."""
    assessment = _owned_assessment(db, teacher_id, assessment_id)
    skill = db.get(Skill, assessment.skill_id)
    questions = _questions(db, assessment.id)
    roster = db.execute(
        select(StudentProfile, User)
        .join(User, User.id == StudentProfile.user_id)
        .where(StudentProfile.classroom_id == assessment.classroom_id)
        .order_by(User.full_name)
    ).all()
    rows = []
    for profile, user in roster:
        attempts = db.scalars(select(AssessmentAttempt).where(
            AssessmentAttempt.assessment_id == assessment.id,
            AssessmentAttempt.student_id == profile.id)
            .order_by(AssessmentAttempt.attempt_number)).all()
        graded = [attempt for attempt in attempts if attempt.status == "graded"]
        best = max((effective_percentage(a) for a in graded), default=None)
        improvement = _improvement(graded)
        rows.append({
            "student_id": profile.id,
            "full_name": user.full_name,
            "skill_name": skill.name if skill else "Unknown",
            "attempts": len(graded),
            "best_percentage": best,
            "passed": best is not None and best >= assessment.passing_score,
            "improvement": improvement,
            "status": _result_status(best, improvement, assessment.passing_score),
            "latest_attempt_id": graded[-1].id if graded else None,
            "violation_count": sum(_violation_count(db, attempt.id) for attempt in attempts),
        })
    attempted = [row for row in rows if row["best_percentage"] is not None]
    percentages = [row["best_percentage"] for row in attempted]
    difficulty_stats: dict[str, dict[str, float]] = {}
    question_stats = []
    for question in questions:
        answers = db.execute(
            select(AssessmentAnswer, AssessmentAttempt)
            .join(AssessmentAttempt, AssessmentAttempt.id == AssessmentAnswer.attempt_id)
            .where(AssessmentAnswer.question_id == question.id,
                   AssessmentAttempt.status == "graded")
        ).all()
        answered = [a for (a, _t) in answers if a.answer is not None]
        correct = sum(1 for (a, _t) in answers if a.is_correct)
        bucket = difficulty_stats.setdefault(question.difficulty, {"correct": 0, "total": 0})
        bucket["correct"] += correct
        bucket["total"] += len(answered)
        question_stats.append({
            "question_id": question.id,
            "prompt": question.prompt,
            "difficulty": question.difficulty,
            "times_answered": len(answered),
            "correct_rate": round(100.0 * correct / len(answered), 2) if answered else 0.0,
        })
    return {
        "assessment_id": assessment.id,
        "title": assessment.title,
        "skill_name": skill.name if skill else "Unknown",
        "passing_score": assessment.passing_score,
        "status": assessment.status,
        "students": rows,
        "aggregates": _aggregates(rows, attempted, percentages, difficulty_stats),
        "question_stats": question_stats,
    }


def _aggregates(rows: list[dict], attempted: list[dict], percentages: list[float],
                difficulty_stats: dict[str, dict[str, float]]) -> dict:
    return {
        "student_count": len(rows),
        "attempted_count": len(attempted),
        "class_average": round(statistics.mean(percentages), 2) if percentages else None,
        "median": round(statistics.median(percentages), 2) if percentages else None,
        "pass_rate": round(100.0 * sum(r["passed"] for r in attempted) / len(attempted), 2)
        if attempted else None,
        "needs_support": [r["full_name"] for r in rows if not r["passed"]],
        "total_violations": sum(r["violation_count"] for r in rows),
        "difficulty_performance": {
            bucket: round(100.0 * stats["correct"] / stats["total"], 2)
            if stats["total"] else 0.0
            for bucket, stats in sorted(difficulty_stats.items())
        },
    }


def _result_status(best: float | None, improvement: float | None, passing: float) -> str:
    if best is None:
        return "not_started"
    if best < passing:
        return "needs_support"
    if best >= 90 or (improvement is not None and improvement >= 10):
        return "strong"
    return "passed"


def override_attempt(db: Session, teacher_id: int, assessment_id: int, attempt_id: int,
                     override_percentage: float, reason: str) -> dict:
    """Auditable grade override: the original automated score stays untouched."""
    assessment = _owned_assessment(db, teacher_id, assessment_id)
    attempt = db.get(AssessmentAttempt, attempt_id)
    if attempt is None or attempt.assessment_id != assessment.id:
        raise not_found("Attempt")
    if attempt.status != "graded":
        raise _conflict("Only graded attempts can be overridden.", "ATTEMPT_NOT_GRADED")
    attempt.override_percentage = override_percentage
    attempt.override_reason = reason
    attempt.overridden_by = teacher_id
    attempt.overridden_at = datetime.now(timezone.utc)
    db.flush()
    profile = db.get(StudentProfile, attempt.student_id)
    if profile is not None:
        record_assessment_evidence(db, profile, assessment)  # override feeds evidence
    db.commit()
    return {"attempt_id": attempt.id, "automated_percentage": attempt.percentage,
            "override_percentage": attempt.override_percentage,
            "override_reason": attempt.override_reason,
            "overridden_by": attempt.overridden_by, "overridden_at": attempt.overridden_at}


def attempt_events_for_teacher(db: Session, teacher_id: int, assessment_id: int,
                               attempt_id: int) -> dict:
    """Proctoring history for one attempt — owner-scoped to this teacher."""
    assessment = _owned_assessment(db, teacher_id, assessment_id)
    attempt = db.get(AssessmentAttempt, attempt_id)
    if attempt is None or attempt.assessment_id != assessment.id:
        raise not_found("Attempt")
    total = _violation_count(db, attempt.id)
    return {"attempt_id": attempt.id, "violation_count": total,
            "violation_limit_reached": _limit_reached(assessment, total),
            "events": _event_rows(db, attempt.id)}


def list_attempts(db: Session, user_id: int, assessment_id: int) -> list[dict]:
    """The student's own attempt history for one assessment."""
    profile = _student_profile(db, user_id)
    assessment = _published_assessment(db, profile, assessment_id)
    attempts = db.scalars(select(AssessmentAttempt).where(
        AssessmentAttempt.assessment_id == assessment_id,
        AssessmentAttempt.student_id == profile.id)
        .order_by(AssessmentAttempt.attempt_number)).all()
    return [{"attempt_id": attempt.id, "attempt_number": attempt.attempt_number,
             "status": attempt.status, "percentage": attempt.percentage,
             "effective_percentage": effective_percentage(attempt),
             "passed": attempt.passed, "auto_submitted": attempt.auto_submitted,
             "submitted_at": attempt.submitted_at,
             "violation_count": _violation_count(db, attempt.id),
             "violation_limit_reached": _limit_reached(assessment, _violation_count(db, attempt.id))}
            for attempt in attempts]
