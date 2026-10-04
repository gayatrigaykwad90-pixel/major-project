from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.progress import ProgressCreate, ProgressResponse, ProgressUpdate
from app.services.progress_service import create_progress as start_progress
from app.services.progress_service import list_progress as get_progress
from app.services.progress_service import update_progress as save_progress

router = APIRouter(prefix="/progress", tags=["progress"])


@router.get("", response_model=list[ProgressResponse])
def list_progress(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return get_progress(db, user.id)


@router.put("/{progress_id}", response_model=ProgressResponse)
def update_progress(progress_id: int, payload: ProgressUpdate, db: Session = Depends(get_db),
                    user: User = Depends(require_role("student"))):
    try:
        return save_progress(db, user.id, progress_id, payload.status)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("", response_model=ProgressResponse, status_code=201)
def create_progress(payload: ProgressCreate, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return start_progress(db, user.id, payload.resource_id)
