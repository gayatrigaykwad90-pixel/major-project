from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import not_found
from app.database import get_db
from app.dependencies import get_current_user
from app.models.career import CareerRole
from app.schemas.career import CareerResponse

router = APIRouter(prefix="/careers", tags=["careers"])
@router.get("", response_model=list[CareerResponse])
def list_careers(limit: int = Query(50, ge=0, le=100), offset: int = Query(0, ge=0), db: Session = Depends(get_db), _=Depends(get_current_user)):
    return db.scalars(
        select(CareerRole)
        .order_by(CareerRole.name, CareerRole.id)
        .offset(offset)
        .limit(min(limit, 100))
    ).all()
@router.get("/{career_id}", response_model=CareerResponse)
def get_career(career_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    career = db.get(CareerRole, career_id)
    if career is None:
        raise not_found("Career")
    return career
