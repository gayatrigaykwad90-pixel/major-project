from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.services.dashboard_service import student_dashboard

router = APIRouter(prefix="/student", tags=["student-dashboard"])


@router.get("/dashboard")
def get_student_dashboard(
    db: Session = Depends(get_db), user: User = Depends(require_role("student"))
):
    """Return the signed-in student's dashboard; identity is never client supplied."""
    return student_dashboard(db, user.id)
