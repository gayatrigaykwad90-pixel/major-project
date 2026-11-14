import hashlib
import logging

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import APIError, forbidden, rate_limited, unauthorized
from app.core.rate_limit import (
    SlidingWindowRateLimiter,
    login_rate_limiter,
)
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.auth import (
    EmailVerificationRequest,
    LoginRequest,
    RegisterRequest,
    RegistrationResponse,
    TeacherRegisterRequest,
    TeacherRegistrationResponse,
    TokenResponse,
    VerificationResendRequest,
    VerificationResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)

# These throttles follow the existing single-process limiter convention. A
# multi-worker deployment should move the counters to shared storage.
verification_ip_limiter = SlidingWindowRateLimiter(
    settings.email_verification_rate_limit_attempts,
    settings.email_verification_rate_limit_window_seconds,
)
verification_account_limiter = SlidingWindowRateLimiter(
    settings.email_verification_rate_limit_attempts,
    settings.email_verification_rate_limit_window_seconds,
)
_RESEND_MESSAGE = "If this account needs verification, an email will be sent shortly."


@router.post(
    "/register",
    response_model=RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    try:
        auth_service.register(db, payload.email, payload.password, payload.full_name)
    except ValueError as exc:
        if str(exc) == "EMAIL_EXISTS":
            raise APIError(409, "Email already registered", "EMAIL_EXISTS") from exc
        raise
    return RegistrationResponse(
        message=(
            "Account created. Check your email to verify it."
            if settings.email_verification_required_for_student_login
            else "Account created. You can now sign in."
        ),
        verification_required=settings.email_verification_required_for_student_login,
    )


@router.post(
    "/register/teacher",
    response_model=TeacherRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_teacher(
    payload: TeacherRegisterRequest,
    db: Session = Depends(get_db),
):
    try:
        auth_service.register_teacher(db, payload.email, payload.password, payload.full_name)
    except ValueError as exc:
        if str(exc) == "EMAIL_EXISTS":
            raise APIError(409, "Email already registered", "EMAIL_EXISTS") from exc
        raise
    return TeacherRegistrationResponse(
        message=(
            "Teacher registration received. Verify your email; your account is awaiting "
            "administrator approval before you can sign in."
        ),
        verification_required=True,
        approval_status="pending",
    )


@router.post("/verify-email", response_model=VerificationResponse)
def verify_email(payload: EmailVerificationRequest, db: Session = Depends(get_db)):
    if not auth_service.verify_email(db, payload.token):
        raise APIError(400, "Verification link is invalid or expired", "VERIFICATION_TOKEN_INVALID")
    return VerificationResponse(
        message="Email verified. Only active and approved accounts can sign in."
    )


@router.post(
    "/resend-verification",
    response_model=VerificationResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def resend_verification(
    payload: VerificationResendRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    account_key = hashlib.sha256(payload.email.lower().encode("utf-8")).hexdigest()
    ip_retry_after = verification_ip_limiter.check_and_record(client_ip)
    if ip_retry_after is None:
        account_retry_after = verification_account_limiter.check_and_record(account_key)
    else:
        # Do not allocate or update attacker-controlled account keys after the
        # address has already exhausted its allowance.
        account_retry_after = ip_retry_after
    if ip_retry_after is None and account_retry_after is None:
        try:
            auth_service.resend_verification(db, payload.email)
        except Exception as exc:
            db.rollback()
            # Keep the public response enumeration-resistant and do not expose
            # outbox/database/provider internals to an unauthenticated caller.
            logger.warning("verification resend failed error_class=%s", type(exc).__name__)
    return VerificationResponse(message=_RESEND_MESSAGE)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    key = request.client.host if request.client else "unknown"
    retry_after = login_rate_limiter.check_and_record(key)
    if retry_after is not None:
        raise rate_limited(retry_after)
    user = auth_service.login(db, payload.email, payload.password)
    if not user:
        raise unauthorized("Invalid email or password", "INVALID_CREDENTIALS")
    login_rate_limiter.reset(key)
    if user.role == "teacher":
        if user.approval_status == "pending":
            raise forbidden("Your teacher account is awaiting administrator approval", "TEACHER_APPROVAL_PENDING")
        if user.approval_status == "rejected":
            raise forbidden("Your teacher registration was rejected", "TEACHER_REGISTRATION_REJECTED")
        if not user.is_active:
            raise forbidden("Your teacher account has been suspended", "ACCOUNT_SUSPENDED")
        if user.email_verified_at is None:
            raise forbidden("Verify your institutional email before signing in", "EMAIL_NOT_VERIFIED")
    elif not user.is_active:
        raise unauthorized("Invalid email or password", "INVALID_CREDENTIALS")
    if (
        user.role == "student"
        and settings.email_verification_required_for_student_login
        and user.email_verified_at is None
    ):
        raise forbidden("Verify your email before signing in", "EMAIL_NOT_VERIFIED")
    return TokenResponse(access_token=auth_service.access_token_for(user))


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    """Identity derived from the session — the client never supplies its own id or role."""
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "approval_status": user.approval_status,
        "is_active": user.is_active,
    }
