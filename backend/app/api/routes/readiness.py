from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.readiness import ReadinessResponse
from app.services.readiness_service import readiness as get_readiness

router = APIRouter(prefix="/readiness", tags=["readiness"])


@router.get("", response_model=ReadinessResponse)
def readiness(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return get_readiness(db, user.id)
