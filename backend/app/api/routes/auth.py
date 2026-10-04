from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.exceptions import APIError, rate_limited, unauthorized
from app.core.rate_limit import login_rate_limiter
from app.core.security import create_access_token
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])
@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    try:
        user = auth_service.register(db, payload.email, payload.password, payload.full_name)
    except ValueError as exc:
        raise APIError(409, "Email already registered", "EMAIL_EXISTS") from exc
    return TokenResponse(access_token=create_access_token(str(user.id), user.role))
@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    # Failed attempts are throttled per client IP before any credential check;
    # a successful login clears that IP's counter.
    key = request.client.host if request.client else "unknown"
    retry_after = login_rate_limiter.retry_after(key)
    if retry_after is not None:
        raise rate_limited(retry_after)
    token = auth_service.login(db, payload.email, payload.password)
    if not token:
        login_rate_limiter.record_failure(key)
        raise unauthorized("Invalid email or password", "INVALID_CREDENTIALS")
    login_rate_limiter.reset(key)
    return TokenResponse(access_token=token)

@router.get("/me")
def me(user: User = Depends(get_current_user)):
    """Identity derived from the session — the client never supplies its own id or role."""
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}
