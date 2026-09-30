from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.recommendation import RecommendationItem
from app.services.recommendation_service import recommendations as get_recommendations

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("", response_model=list[RecommendationItem])
def recommendations(limit: int = Query(10, ge=0, le=100), db: Session = Depends(get_db),
                    user: User = Depends(require_role("student"))):
    return get_recommendations(db, user.id, limit=limit)
