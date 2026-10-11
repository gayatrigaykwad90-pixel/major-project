from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.assessment import (
    AssessmentCreate,
    AssessmentUpdate,
    OverrideRequest,
    QuestionCreate,
)
from app.schemas.teacher import TeacherNoteCreate, TeacherNoteResponse
from app.services import assessment_service
from app.services.dashboard_service import teacher_dashboard
from app.services.teacher_service import (
    create_note,
    list_classrooms,
    list_notes,
    list_students,
    student_detail,
)

router = APIRouter(prefix="/teacher", tags=["teacher"])


@router.get("/dashboard")
def teacher_dashboard_route(
    db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))
):
    return teacher_dashboard(db, teacher.id)


@router.get("/students")
def teacher_students(
    db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))
):
    return list_students(db, teacher.id)


@router.get("/classrooms")
def teacher_classrooms(
    db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))
):
    """Classrooms assigned to this teacher; identity and scope come from the session."""
    return list_classrooms(db, teacher.id)


@router.get("/students/{student_id}")
def teacher_student(
    student_id: int, db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))
):
    return student_detail(db, teacher.id, student_id)


@router.post("/students/{student_id}/notes", response_model=TeacherNoteResponse, status_code=201)
def add_note(
    student_id: int,
    payload: TeacherNoteCreate,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    return create_note(db, teacher.id, student_id, payload.note, payload.skill_id)


@router.get("/students/{student_id}/notes", response_model=list[TeacherNoteResponse])
def student_notes(
    student_id: int, db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))
):
    return list_notes(db, teacher.id, student_id)


# --- Assessments -----------------------------------------------------------


@router.get("/assessments")
def teacher_assessments(
    db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))
):
    return assessment_service.list_teacher_assessments(db, teacher.id)


@router.post("/assessments", status_code=201)
def create_assessment(
    payload: AssessmentCreate,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    return assessment_service.create_assessment(db, teacher.id, payload.model_dump())


@router.get("/assessments/{assessment_id}")
def get_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    return assessment_service.get_teacher_assessment(db, teacher.id, assessment_id)


@router.patch("/assessments/{assessment_id}")
def update_assessment(
    assessment_id: int,
    payload: AssessmentUpdate,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    return assessment_service.update_assessment(
        db,
        teacher.id,
        assessment_id,
        payload.model_dump(exclude_unset=True, exclude_none=False),
    )


@router.post("/assessments/{assessment_id}/questions", status_code=201)
def add_question(
    assessment_id: int,
    payload: QuestionCreate,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    return assessment_service.add_question(db, teacher.id, assessment_id, payload.model_dump())


@router.delete("/assessments/{assessment_id}/questions/{question_id}", status_code=204)
def delete_question(
    assessment_id: int,
    question_id: int,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    assessment_service.remove_question(db, teacher.id, assessment_id, question_id)


@router.post("/assessments/{assessment_id}/publish")
def publish_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    return assessment_service.set_published(db, teacher.id, assessment_id, publish=True)


@router.post("/assessments/{assessment_id}/unpublish")
def unpublish_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    return assessment_service.set_published(db, teacher.id, assessment_id, publish=False)


@router.get("/assessments/{assessment_id}/results")
def assessment_results(
    assessment_id: int,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    return assessment_service.assessment_results(db, teacher.id, assessment_id)


@router.get("/assessments/{assessment_id}/attempts/{attempt_id}/events")
def attempt_events(
    assessment_id: int,
    attempt_id: int,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    """Proctoring events for one attempt, scoped to the owned assessment."""
    return assessment_service.attempt_events_for_teacher(
        db, teacher.id, assessment_id, attempt_id
    )


@router.post("/assessments/{assessment_id}/attempts/{attempt_id}/override")
def override(
    assessment_id: int,
    attempt_id: int,
    payload: OverrideRequest,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    return assessment_service.override_attempt(
        db,
        teacher.id,
        assessment_id,
        attempt_id,
        payload.override_percentage,
        payload.reason,
    )
