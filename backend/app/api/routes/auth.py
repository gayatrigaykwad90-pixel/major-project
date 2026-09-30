from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.services import auth_service
from app.core.security import create_access_token
from app.core.exceptions import APIError, unauthorized
router = APIRouter(prefix="/auth", tags=["auth"])
@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    try: user = auth_service.register(db, payload.email, payload.password, payload.full_name)
    except ValueError: raise APIError(409, "Email already registered", "EMAIL_EXISTS")
    return TokenResponse(access_token=create_access_token(str(user.id), user.role))
@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    token = auth_service.login(db, payload.email, payload.password)
    if not token: raise unauthorized("Invalid email or password", "INVALID_CREDENTIALS")
    return TokenResponse(access_token=token)
