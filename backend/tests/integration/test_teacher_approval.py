from uuid import uuid4

from sqlalchemy import select

from app.core.security import create_access_token
from app.database import SessionLocal
from app.models import EmailNotificationOutbox, User
from app.services.email_verification import verification_token_for_event
from tests.conftest import PASSWORD


def register_teacher(client, email=None, **extra):
    email = email or f"teacher-application-{uuid4().hex}@example.com"
    response = client.post(
        "/api/auth/register/teacher",
        json={
            "email": email,
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "full_name": "Applicant Teacher",
            **extra,
        },
    )
    return email, response


def teacher_token(email):
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        return create_access_token(str(user.id), user.role)


def verification_token(email):
    with SessionLocal() as db:
        event = db.scalar(
            select(EmailNotificationOutbox)
            .where(
                EmailNotificationOutbox.recipient_email == email,
                EmailNotificationOutbox.notification_type == "email_verification",
            )
            .order_by(EmailNotificationOutbox.id.desc())
        )
        return verification_token_for_event(event.event_key)


def test_student_registration_stays_student_and_cannot_self_register_as_admin(client):
    email = f"student-role-{uuid4().hex}@example.com"
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": "Regular Student",
            "role": "placement_admin",
        },
    )
    assert response.status_code == 201
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user.role == "student"
        assert user.password_hash != PASSWORD


def test_teacher_registration_is_pending_verified_and_duplicate_safe(client):
    email, response = register_teacher(client)
    assert response.status_code == 201
    assert response.json()["approval_status"] == "pending"
    assert "awaiting administrator approval" in response.json()["message"]
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user.role == "teacher"
        assert user.approval_status == "pending"
        assert user.email_verified_at is None
        assert user.password_hash != PASSWORD
        assert db.scalar(
            select(EmailNotificationOutbox.id).where(
                EmailNotificationOutbox.recipient_email == email,
                EmailNotificationOutbox.notification_type == "email_verification",
            )
        )

    duplicate = client.post(
        "/api/auth/register/teacher",
        json={
            "email": email,
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "full_name": "Duplicate Applicant",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error_code"] == "EMAIL_EXISTS"

    mismatch_email, mismatch = register_teacher(
        client,
        email=f"mismatch-{uuid4().hex}@example.com",
        confirm_password="different-password",
    )
    assert mismatch.status_code == 422
    with SessionLocal() as db:
        assert db.scalar(select(User).where(User.email == mismatch_email)) is None


def test_public_teacher_registration_cannot_select_an_admin_role(client):
    email, response = register_teacher(client, role="placement_admin", is_active=True)
    assert response.status_code == 201
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user.role == "teacher"
        assert user.approval_status == "pending"


def test_pending_teacher_is_blocked_from_login_and_teacher_apis(client):
    email, response = register_teacher(client)
    assert response.status_code == 201

    login = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 403
    assert login.json()["error_code"] == "TEACHER_APPROVAL_PENDING"
    protected = client.get(
        "/api/teacher/dashboard",
        headers={"Authorization": f"Bearer {teacher_token(email)}"},
    )
    assert protected.status_code == 403
    assert protected.json()["error_code"] == "TEACHER_APPROVAL_PENDING"

    verified = client.post("/api/auth/verify-email", json={"token": verification_token(email)})
    assert verified.status_code == 200
    assert verified.json()["message"] == "Email verified. Only active and approved accounts can sign in."
    still_pending = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert still_pending.status_code == 403
    assert still_pending.json()["error_code"] == "TEACHER_APPROVAL_PENDING"


def test_only_admin_can_list_approve_reject_and_suspend_teacher_accounts(client, student, teacher, admin):
    pending_email, created = register_teacher(client)
    assert created.status_code == 201
    with SessionLocal() as db:
        pending = db.scalar(select(User).where(User.email == pending_email))
        pending_id = pending.id
        assert db.scalar(select(User).where(User.email == teacher["email"])).approval_status == "approved"

    pending_path = "/api/admin/teachers/pending"
    approved_path = "/api/admin/teachers/approved"
    with SessionLocal() as db:
        existing_teacher_id = db.scalar(select(User.id).where(User.email == teacher["email"]))
    for account in (student, teacher):
        assert client.get(pending_path, headers=account["headers"]).status_code == 403
        assert client.get(approved_path, headers=account["headers"]).status_code == 403
        assert client.post(
            f"/api/admin/teachers/{pending_id}/approve", headers=account["headers"]
        ).status_code == 403
        assert client.post(
            f"/api/admin/teachers/{pending_id}/reject", headers=account["headers"]
        ).status_code == 403
        assert client.post(
            f"/api/admin/teachers/{existing_teacher_id}/suspend", headers=account["headers"]
        ).status_code == 403

    listed = client.get(pending_path, headers=admin["headers"])
    assert listed.status_code == 200
    pending_rows = listed.json()
    applicant = next(row for row in pending_rows if row["email"] == pending_email)
    assert "password_hash" not in applicant
    assert "verification_token" not in applicant

    approved = client.post(
        f"/api/admin/teachers/{pending_id}/approve", headers=admin["headers"]
    )
    assert approved.status_code == 200
    assert approved.json()["approval_status"] == "approved"
    assert approved.json()["is_active"] is True
    assert approved.json()["approval_reviewed_at"]
    assert pending_email not in {
        row["email"] for row in client.get(pending_path, headers=admin["headers"]).json()
    }
    approved_rows = client.get(
        "/api/admin/teachers/approved", headers=admin["headers"]
    ).json()
    assert pending_email in {row["email"] for row in approved_rows}

    with SessionLocal() as db:
        user_id = db.scalar(select(User.id).where(User.email == pending_email))
    unverified_login = client.post(
        "/api/auth/login", json={"email": pending_email, "password": PASSWORD}
    )
    assert unverified_login.status_code == 403
    assert unverified_login.json()["error_code"] == "EMAIL_NOT_VERIFIED"
    verified = client.post(
        "/api/auth/verify-email", json={"token": verification_token(pending_email)}
    )
    assert verified.status_code == 200
    authenticated = client.post(
        "/api/auth/login", json={"email": pending_email, "password": PASSWORD}
    )
    assert authenticated.status_code == 200
    dashboard = client.get(
        "/api/teacher/dashboard",
        headers={"Authorization": f"Bearer {authenticated.json()['access_token']}"},
    )
    assert dashboard.status_code == 200

    suspended = client.post(
        f"/api/admin/teachers/{user_id}/suspend", headers=admin["headers"]
    )
    assert suspended.status_code == 200
    assert suspended.json()["is_active"] is False
    blocked_login = client.post(
        "/api/auth/login", json={"email": pending_email, "password": PASSWORD}
    )
    assert blocked_login.status_code == 403
    assert blocked_login.json()["error_code"] == "ACCOUNT_SUSPENDED"
    old_token_blocked = client.get(
        "/api/teacher/dashboard",
        headers={"Authorization": f"Bearer {authenticated.json()['access_token']}"},
    )
    assert old_token_blocked.status_code == 403
    assert old_token_blocked.json()["error_code"] == "ACCOUNT_SUSPENDED"


def test_admin_can_reject_teacher_and_rejection_blocks_old_sessions(client, admin):
    email, created = register_teacher(client)
    assert created.status_code == 201
    token = teacher_token(email)
    with SessionLocal() as db:
        user_id = db.scalar(select(User).where(User.email == email)).id

    rejected = client.post(
        f"/api/admin/teachers/{user_id}/reject", headers=admin["headers"]
    )
    assert rejected.status_code == 200
    assert rejected.json()["approval_status"] == "rejected"
    assert rejected.json()["is_active"] is False

    login = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 403
    assert login.json()["error_code"] == "TEACHER_REGISTRATION_REJECTED"
    protected = client.get(
        "/api/teacher/dashboard", headers={"Authorization": f"Bearer {token}"}
    )
    assert protected.status_code == 403
    assert protected.json()["error_code"] == "TEACHER_REGISTRATION_REJECTED"


def test_existing_teacher_and_admin_accounts_remain_approved_and_usable(client, teacher, admin):
    for account, role in ((teacher, "teacher"), (admin, "placement_admin")):
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == account["email"]))
            assert user.approval_status == "approved"
        response = client.post(
            "/api/auth/login",
            json={"email": account["email"], "password": PASSWORD},
        )
        assert response.status_code == 200
        me = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {response.json()['access_token']}"},
        )
        assert me.status_code == 200
        assert me.json()["role"] == role
