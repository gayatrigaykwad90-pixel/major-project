from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.exceptions import APIError, rate_limited
from app.core.rate_limit import ai_coach_rate_limiter
from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.ai_coach import CoachRequest, CoachResponse
from app.services.ai_coach_service import CoachUnavailable, ask_coach

router = APIRouter(prefix="/ai", tags=["ai-coach"])
UNAVAILABLE_MESSAGE = (
    "AI Coach is temporarily unavailable. Your skill analysis and learning "
    "recommendations are still available."
)


@router.post("/coach", response_model=CoachResponse)
def coach(
    payload: CoachRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("student")),
):
    client_host = request.client.host if request.client else "unknown"
    rate_key = f"{user.id}:{client_host}"
    retry_after = ai_coach_rate_limiter.retry_after(rate_key)
    if retry_after is not None:
        raise rate_limited(retry_after, "AI Coach is being used too frequently. Try again shortly.")
    ai_coach_rate_limiter.record_attempt(rate_key)
    try:
        return ask_coach(db, user.id, payload.message)
    except CoachUnavailable as exc:
        raise APIError(503, UNAVAILABLE_MESSAGE, "AI_COACH_UNAVAILABLE") from exc
