from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.learning_path import LearningPathResponse
from app.services.learning_path_service import learning_path as build_learning_path

router = APIRouter(prefix="/learning-path", tags=["learning-path"])


@router.get("", response_model=LearningPathResponse)
def learning_path(limit: int = Query(30, ge=0, le=100), db: Session = Depends(get_db),
                  user: User = Depends(require_role("student"))):
    return {"steps": build_learning_path(db, user.id, limit=limit)}
