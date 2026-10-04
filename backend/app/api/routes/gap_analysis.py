from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.exceptions import not_found
from app.database import get_db
from app.dependencies import require_role
from app.models.career import CareerRole
from app.models.student import StudentProfile
from app.models.user import User
from app.schemas.gap_analysis import GapAnalysisRequest
from app.services.gap_analysis_service import gap_analysis

router = APIRouter(prefix="/gap-analysis", tags=["gap-analysis"])
@router.post("")
def analyze_gap(payload: GapAnalysisRequest, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    if db.get(CareerRole, payload.career_id) is None:
        raise not_found("Career")
    profile = db.query(StudentProfile).filter_by(user_id=user.id).first()
    return {"career_id": payload.career_id, "items": gap_analysis(db, profile.id, payload.career_id) if profile else []}
