from typing import Callable

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import forbidden, unauthorized
from app.core.security import decode_access_token
from app.database import get_db
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    user_id = decode_access_token(token) if token else None
    user = db.get(User, int(user_id)) if user_id else None
    if not user:
        raise unauthorized()
    if user.role == "teacher":
        if user.approval_status == "pending":
            raise forbidden("Your teacher account is awaiting administrator approval", "TEACHER_APPROVAL_PENDING")
        if user.approval_status == "rejected":
            raise forbidden("Your teacher registration was rejected", "TEACHER_REGISTRATION_REJECTED")
        if not user.is_active:
            raise forbidden("Your teacher account has been suspended", "ACCOUNT_SUSPENDED")
        if user.email_verified_at is None:
            raise forbidden("Verify your institutional email before using teacher features", "EMAIL_NOT_VERIFIED")
    elif not user.is_active:
        raise unauthorized()
    if (
        user.role == "student"
        and settings.email_verification_required_for_student_login
        and user.email_verified_at is None
    ):
        raise forbidden("Verify your email before using student features", "EMAIL_NOT_VERIFIED")
    return user


def require_role(role: str) -> Callable:
    """Authorize against the persisted account role, never a client-supplied claim."""
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role != role:
            raise forbidden()
        return user
    return dependency
