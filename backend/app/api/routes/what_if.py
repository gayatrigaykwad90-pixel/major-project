from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.what_if import WhatIfRequest, WhatIfResponse
from app.services.what_if_service import simulate as run_simulation

router = APIRouter(prefix="/what-if", tags=["what-if"])


@router.post("", response_model=WhatIfResponse)
def simulate(payload: WhatIfRequest, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    try:
        return run_simulation(db, user.id, payload.improvements)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
