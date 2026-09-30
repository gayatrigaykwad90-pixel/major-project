from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.curriculum import CurriculumGapResponse
from app.services.curriculum_service import curriculum_gaps

router = APIRouter(prefix="/curriculum-gap", tags=["curriculum-gap"])


@router.get("", response_model=CurriculumGapResponse)
def curriculum_gap(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return {"gaps": curriculum_gaps(db, user.id)}
