from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import APIError, not_found
from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.admin import TeacherAccountResponse

router = APIRouter(prefix="/admin/teachers", tags=["teacher-accounts"])


def _teacher(db: Session, user_id: int) -> User:
    user = db.scalar(select(User).where(User.id == user_id, User.role == "teacher").with_for_update())
    if user is None:
        raise not_found("Teacher account")
    return user


@router.get("/pending", response_model=list[TeacherAccountResponse])
def pending_teachers(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role("placement_admin")),
):
    return db.scalars(
        select(User)
        .where(User.role == "teacher", User.approval_status == "pending")
        .order_by(User.created_at, User.id)
    ).all()


@router.get("/approved", response_model=list[TeacherAccountResponse])
def approved_teachers(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role("placement_admin")),
):
    return db.scalars(
        select(User)
        .where(User.role == "teacher", User.approval_status == "approved")
        .order_by(User.full_name, User.id)
    ).all()


@router.post("/{user_id}/approve", response_model=TeacherAccountResponse)
def approve_teacher(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("placement_admin")),
):
    teacher = _teacher(db, user_id)
    if teacher.approval_status != "pending":
        raise APIError(409, "Only pending teacher registrations can be approved", "TEACHER_NOT_PENDING")
    teacher.approval_status = "approved"
    teacher.approval_reviewed_at = datetime.now(timezone.utc)
    teacher.approval_reviewed_by_id = admin.id
    teacher.is_active = True
    db.commit()
    db.refresh(teacher)
    return teacher


@router.post("/{user_id}/reject", response_model=TeacherAccountResponse)
def reject_teacher(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("placement_admin")),
):
    teacher = _teacher(db, user_id)
    if teacher.approval_status != "pending":
        raise APIError(409, "Only pending teacher registrations can be rejected", "TEACHER_NOT_PENDING")
    teacher.approval_status = "rejected"
    teacher.approval_reviewed_at = datetime.now(timezone.utc)
    teacher.approval_reviewed_by_id = admin.id
    teacher.is_active = False
    db.commit()
    db.refresh(teacher)
    return teacher


@router.post("/{user_id}/suspend", response_model=TeacherAccountResponse)
def suspend_teacher(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("placement_admin")),
):
    teacher = _teacher(db, user_id)
    if teacher.approval_status != "approved" or not teacher.is_active:
        raise APIError(409, "Only active, approved teacher accounts can be suspended", "TEACHER_NOT_ACTIVE")
    teacher.is_active = False
    teacher.approval_reviewed_at = datetime.now(timezone.utc)
    teacher.approval_reviewed_by_id = admin.id
    db.commit()
    db.refresh(teacher)
    return teacher
