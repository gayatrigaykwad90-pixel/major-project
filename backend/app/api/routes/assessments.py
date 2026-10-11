from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.assessment import (
    AttemptEventCreate,
    SaveAnswersRequest,
    SubmitAttemptRequest,
)
from app.services import assessment_service

router = APIRouter(prefix="/assessments", tags=["assessments"])


@router.get("")
def list_assessments(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    """Published assessments for the student's enrolled classroom."""
    return assessment_service.list_student_assessments(db, user.id)


@router.get("/attempts/{attempt_id}")
def attempt_result(attempt_id: int, db: Session = Depends(get_db),
                   user: User = Depends(require_role("student"))):
    return assessment_service.get_attempt_result(db, user.id, attempt_id)


@router.post("/{assessment_id}/attempts", status_code=201)
def start_attempt(assessment_id: int, db: Session = Depends(get_db),
                  user: User = Depends(require_role("student"))):
    """Start (or resume) an attempt; returns questions without answer keys."""
    return assessment_service.start_attempt(db, user.id, assessment_id)


@router.get("/{assessment_id}/attempts")
def attempt_history(assessment_id: int, db: Session = Depends(get_db),
                    user: User = Depends(require_role("student"))):
    return assessment_service.list_attempts(db, user.id, assessment_id)


@router.put("/attempts/{attempt_id}/answers")
def save_answers(attempt_id: int, payload: SaveAnswersRequest, db: Session = Depends(get_db),
                 user: User = Depends(require_role("student"))):
    """Persist in-progress selections (resume-safe). Never returns answer keys."""
    return assessment_service.save_answers(
        db, user.id, attempt_id,
        [entry.model_dump() for entry in payload.answers],
    )


@router.get("/attempts/{attempt_id}/events")
def attempt_event_history(attempt_id: int, db: Session = Depends(get_db),
                          user: User = Depends(require_role("student"))):
    """Authoritative violation count plus the attempt's event history."""
    return assessment_service.attempt_events(db, user.id, attempt_id)


@router.post("/attempts/{attempt_id}/events", status_code=201)
def record_attempt_event(attempt_id: int, payload: AttemptEventCreate,
                         db: Session = Depends(get_db),
                         user: User = Depends(require_role("student"))):
    """Append one exam-mode signal; count is always re-derived server-side."""
    return assessment_service.record_attempt_event(
        db, user.id, attempt_id, payload.event_type, payload.detail,
    )


@router.post("/attempts/{attempt_id}/submit")
def submit_attempt(attempt_id: int, payload: SubmitAttemptRequest, db: Session = Depends(get_db),
                   user: User = Depends(require_role("student"))):
    """Server-side grading; response includes keys, feedback, and next step."""
    return assessment_service.submit_attempt(
        db, user.id, attempt_id,
        [entry.model_dump() for entry in payload.answers],
    )
