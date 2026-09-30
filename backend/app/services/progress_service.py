"""Student-owned learning progress reads and updates."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import not_found
from app.models.progress import LearningProgress
from app.models.learning_resource import LearningResource
from app.models.student import StudentProfile
from app.services.profile_service import get_profile

VALID_STATUSES = {"not_started", "in_progress", "completed", "paused"}


def list_progress(db: Session, user_id: int) -> list[LearningProgress]:
    profile = get_profile(db, user_id)
    return db.scalars(select(LearningProgress).where(LearningProgress.student_id == profile.id)
                      .order_by(LearningProgress.id)).all()


def update_progress(db: Session, user_id: int, progress_id: int, status: str) -> LearningProgress:
    if status not in VALID_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(VALID_STATUSES))}")
    profile = get_profile(db, user_id)
    progress = db.scalar(select(LearningProgress).where(
        LearningProgress.id == progress_id, LearningProgress.student_id == profile.id))
    if progress is None:
        raise not_found("learning progress")
    progress.status = status
    db.commit()
    db.refresh(progress)
    return progress


def create_progress(db: Session, user_id: int, resource_id: int) -> LearningProgress:
    profile = get_profile(db, user_id)
    if db.get(LearningResource, resource_id) is None:
        raise not_found("learning resource")
    progress = db.scalar(select(LearningProgress).where(
        LearningProgress.student_id == profile.id, LearningProgress.resource_id == resource_id))
    if progress is None:
        progress = LearningProgress(student_id=profile.id, resource_id=resource_id, status="not_started")
        db.add(progress)
        db.commit()
        db.refresh(progress)
    return progress
