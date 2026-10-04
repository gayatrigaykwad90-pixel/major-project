from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.student import StudentProfile
from app.models.user import User


def register(db: Session, email: str, password: str, full_name: str) -> User:
    if db.scalar(select(User).where(User.email == email.strip().lower())):
        raise ValueError("EMAIL_EXISTS")
    user = User(email=email.strip().lower(), password_hash=hash_password(password), full_name=full_name.strip())
    db.add(user)
    try:
        db.flush()
        db.add(StudentProfile(user_id=user.id))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("EMAIL_EXISTS") from exc
    db.refresh(user)
    return user

def login(db: Session, email: str, password: str) -> str | None:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    return create_access_token(str(user.id), user.role) if user and user.is_active and verify_password(password, user.password_hash) else None
