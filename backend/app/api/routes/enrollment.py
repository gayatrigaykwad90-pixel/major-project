from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import not_found
from app.database import get_db
from app.dependencies import require_role
from app.models.student import StudentProfile
from app.models.user import User
from app.schemas.enrollment import (
    EnrollmentRequestItem,
    EnrollmentRequestResponse,
    EnrollmentRespondRequest,
    PendingEnrollmentRequestItem,
)
from app.services import enrollment_service

student_router = APIRouter(prefix="/student", tags=["enrollment"])


@student_router.get("/classrooms")
def browse_classrooms(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    return enrollment_service.list_classrooms(db, profile.id) if profile else []


@student_router.post(
    "/classrooms/{classroom_id}/enrollment-request",
    response_model=EnrollmentRequestResponse,
    status_code=201,
)
def create_enrollment_request(
    classroom_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("student")),
):
    """Request enrollment into a classroom. Idempotent — returns existing request if any."""
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    if profile is None:
        raise not_found("Student profile")
    req = enrollment_service.request_enrollment(db, profile.id, classroom_id)
    return {
        "request_id": req.id,
        "student_id": req.student_id,
        "classroom_id": req.classroom_id,
        "status": req.status,
        "requested_at": req.requested_at.isoformat(),
    }


@student_router.get("/enrollment-requests", response_model=list[EnrollmentRequestItem])
def list_my_enrollment_requests(
    db: Session = Depends(get_db), user: User = Depends(require_role("student"))
):
    """List the signed-in student's own enrollment requests."""
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    if profile is None:
        return []
    return enrollment_service.list_student_requests(db, profile.id)


teacher_router = APIRouter(prefix="/teacher", tags=["enrollment"])


@teacher_router.get("/enrollment-requests", response_model=list[PendingEnrollmentRequestItem])
def list_pending_enrollment_requests(
    db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))
):
    """List pending enrollment requests for classrooms owned by this teacher."""
    return enrollment_service.list_pending_requests(db, teacher.id)


@teacher_router.post(
    "/enrollment-requests/{request_id}/respond",
    response_model=EnrollmentRequestResponse,
)
def respond_to_enrollment_request(
    request_id: int,
    payload: EnrollmentRespondRequest,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_role("teacher")),
):
    """Approve or reject an enrollment request. Only the owning teacher may respond."""
    req = enrollment_service.respond_to_request(
        db, request_id, teacher.id, payload.approve, payload.note
    )
    return {
        "request_id": req.id,
        "student_id": req.student_id,
        "classroom_id": req.classroom_id,
        "status": req.status,
        "requested_at": req.requested_at.isoformat(),
    }


admin_router = APIRouter(prefix="/admin", tags=["enrollment"])


@admin_router.get("/enrollment-requests", response_model=list[PendingEnrollmentRequestItem])
def list_all_enrollment_requests(
    db: Session = Depends(get_db), admin: User = Depends(require_role("placement_admin"))
):
    """List all enrollment requests organization-wide (admin view)."""
    return enrollment_service.list_all_requests(db)


@admin_router.get("/enrollment-requests/pending-count")
def pending_enrollment_request_count(
    db: Session = Depends(get_db), admin: User = Depends(require_role("placement_admin"))
):
    """Return the organization-wide count of pending enrollment requests."""
    return {"pending_count": enrollment_service.count_pending_requests(db)}


__all__ = ["student_router", "teacher_router", "admin_router"]
