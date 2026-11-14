"""Provision a new placement administrator account for EduGraph.

Usage:
    python scripts/create_admin.py dev@example.com "Dev User"

The script:
- Accepts administrator email and full name as command-line arguments.
- Prompts securely for a password using getpass (never prints or logs the password).
- Hashes the password using the project's existing bcrypt utility
  (app.core.security.hash_password).
- Assigns role ``placement_admin``, sets ``is_active=True`` and
  ``approval_status="approved"``.
- Refuses to overwrite an existing account with the same email.
- Refuses to promote an existing student or teacher account.
- Checks for duplicate email addresses in the database.
- Commits only the new admin record; rolls back safely on errors.
- Never prints password hashes or secrets.
"""

import sys
from getpass import getpass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.database import SessionLocal
from app.models.user import User


def provision_admin(email: str, full_name: str) -> None:
    """Create a new placement admin account.

    Args:
        email: The administrator's email address (must be unique).
        full_name: The administrator's full name.

    Raises:
        ValueError: If the account already exists or the email is a duplicate.
    """
    if not email or not email.strip():
        raise ValueError("Email address is required.")
    if not full_name or not full_name.strip():
        raise ValueError("Full name is required.")

    email = email.strip().lower()
    full_name = full_name.strip()

    password_plain = getpass(prompt="Enter password for the new administrator: ")
    if not password_plain or not password_plain.strip():
        raise ValueError("Password cannot be empty.")

    password_hash = hash_password(password_plain.strip())

    with SessionLocal() as db:
        # Check if an account with this email already exists.
        existing = db.scalar(select(User).filter_by(email=email))
        if existing is not None:
            raise ValueError(
                f"An account with email '{email}' already exists "
                f"(role={existing.role}, is_active={existing.is_active}). "
                "Refusing to overwrite or promote existing accounts."
            )

        admin = User(
            email=email,
            full_name=full_name,
            password_hash=password_hash,
            role="placement_admin",
            is_active=True,
            approval_status="approved",
        )

        db.add(admin)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise ValueError(
                f"Failed to create administrator account '{email}': {exc}"
            ) from exc

        print(
            f"Successfully provisioned administrator: "
            f"email={admin.email}, role={admin.role}, "
            f"is_active={admin.is_active}, approval_status={admin.approval_status}"
        )


def main() -> None:
    if len(sys.argv) < 3:
        print(
            "Usage: python scripts/create_admin.py <email> <full_name>\n"
            "Example: python scripts/create_admin.py dev@example.com \"Dev User\"",
            file=sys.stderr,
        )
        sys.exit(1)

    email = sys.argv[1]
    full_name = sys.argv[2]

    try:
        provision_admin(email, full_name)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()