"""Upload abuse protection: per-file cap, cumulative quota, throttling, deletion.

Covers the audit findings: no cumulative storage quota, no upload throttling,
and no way for a student to remove a document (which kept quota consumed).
"""

import threading
import uuid
from pathlib import Path

from sqlalchemy import func, select

from app.config import settings
from app.core.exceptions import APIError
from app.core.rate_limit import upload_rate_limiter
from app.models.document import Document, DocumentProcessingJob
from app.models.student import StudentProfile
from app.models.user import User
from app.services.document_service import save_and_process_upload

PDF_BYTES = b"%PDF-1.4\nEduGraph upload-quota test payload\n%%EOF\n"


def _upload(client, headers, content=PDF_BYTES, name="resume.pdf"):
    return client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": (name, content, "application/pdf")},
    )


def _new_student(client) -> dict:
    email = f"quota-{uuid.uuid4().hex[:8]}@example.com"
    created = client.post("/api/auth/register", json={
        "email": email, "password": "quota-password-1", "full_name": "Quota Tester",
    })
    assert created.status_code == 201, created.text
    return {"email": email, "headers": {"Authorization": f"Bearer {created.json()['access_token']}"}}


def test_upload_protection_settings_and_docs_are_wired():
    """Config keys, limiter wiring, and documented env examples stay in sync."""
    assert settings.max_storage_bytes_per_owner >= settings.max_upload_bytes
    assert settings.upload_rate_limit_attempts >= 1
    assert settings.upload_rate_limit_window_seconds >= 1
    assert upload_rate_limiter.attempts == settings.upload_rate_limit_attempts
    assert upload_rate_limiter.window_seconds == settings.upload_rate_limit_window_seconds
    env_example = Path(__file__).resolve().parents[3] / ".env.example"
    text = env_example.read_text(encoding="utf-8")
    for key in ("MAX_STORAGE_BYTES_PER_OWNER", "UPLOAD_RATE_LIMIT_ATTEMPTS",
                "UPLOAD_RATE_LIMIT_WINDOW_SECONDS"):
        assert key in text, f"{key} must be documented in .env.example"


def test_per_file_size_limit_is_still_enforced(client, student, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_bytes", 8)
    response = _upload(client, student["headers"], content=b"123456789")
    assert response.status_code == 413
    assert response.json()["error_code"] == "FILE_TOO_LARGE"
    assert client.get("/api/documents", headers=student["headers"]).json() == []


def test_quota_boundary_allows_exact_fit_then_blocks(client, student, monkeypatch):
    monkeypatch.setattr(settings, "max_storage_bytes_per_owner", len(PDF_BYTES))
    upload_dir = Path(settings.upload_dir)
    before = set(upload_dir.iterdir()) if upload_dir.exists() else set()

    first = _upload(client, student["headers"])
    assert first.status_code == 201, first.text  # exact fit is allowed

    second = _upload(client, student["headers"])
    assert second.status_code == 413
    assert second.json()["error_code"] == "STORAGE_QUOTA_EXCEEDED"
    assert isinstance(second.json()["detail"], str)

    listing = client.get("/api/documents", headers=student["headers"])
    assert len(listing.json()) == 1, "blocked upload must not create a row"
    assert len(set(upload_dir.iterdir())) == len(before) + 1, "blocked upload must not write a file"


def test_quota_is_per_student_not_global(client, student, monkeypatch):
    monkeypatch.setattr(settings, "max_storage_bytes_per_owner", len(PDF_BYTES))
    other = _new_student(client)
    assert _upload(client, student["headers"]).status_code == 201
    assert _upload(client, other["headers"]).status_code == 201  # own quota untouched
    assert _upload(client, student["headers"]).status_code == 413
    assert _upload(client, other["headers"]).status_code == 413


def test_upload_rate_limit_is_per_student(client, student, monkeypatch):
    monkeypatch.setattr(upload_rate_limiter, "attempts", 2)
    assert _upload(client, student["headers"]).status_code == 201
    assert _upload(client, student["headers"]).status_code == 201

    blocked = _upload(client, student["headers"])
    assert blocked.status_code == 429
    assert blocked.json()["error_code"] == "RATE_LIMITED"
    assert "Retry-After" in blocked.headers

    other = _new_student(client)  # separate key: other students stay under limit
    assert _upload(client, other["headers"]).status_code == 201


def test_concurrent_uploads_cannot_exceed_quota(client, student, monkeypatch):
    assert _upload(client, student["headers"]).status_code == 201  # profile + 1st doc
    monkeypatch.setattr(settings, "max_storage_bytes_per_owner", 2 * len(PDF_BYTES))
    from app.database import SessionLocal

    with SessionLocal() as db:
        user_id = db.scalar(select(User.id).where(User.email == student["email"]))

    barrier = threading.Barrier(2)
    results: list[str] = []

    def attempt():
        with SessionLocal() as db:
            barrier.wait(timeout=10)
            try:
                save_and_process_upload(db, user_id, "concurrent.pdf", "application/pdf", PDF_BYTES)
                results.append("ok")
            except APIError as exc:
                results.append(exc.detail["error_code"])
            except Exception as exc:  # pragma: no cover - surfaced by the assert below
                results.append(f"unexpected:{exc!r}")

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(results) == ["STORAGE_QUOTA_EXCEEDED", "ok"], results
    with SessionLocal() as db:
        profile_id = db.scalar(select(StudentProfile.id).where(StudentProfile.user_id == user_id))
        stored = int(db.scalar(
            select(func.coalesce(func.sum(Document.size_bytes), 0)).where(Document.student_id == profile_id)
        ) or 0)
    assert stored == 2 * len(PDF_BYTES), "quota must hold under concurrent uploads"


def test_owner_delete_removes_row_jobs_and_file(client, student):
    from app.database import SessionLocal

    uploaded = _upload(client, student["headers"])
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["id"]
    with SessionLocal() as db:
        storage_key = db.query(Document).filter_by(id=document_id).one().storage_key
    stored = Path(settings.upload_dir) / storage_key
    assert stored.exists()

    response = client.delete(f"/api/documents/{document_id}", headers=student["headers"])
    assert response.status_code == 204
    assert response.content == b"", "204 carries no body"
    assert not stored.exists(), "stored file must be removed with the row"
    with SessionLocal() as db:
        assert db.query(Document).filter_by(id=document_id).count() == 0
        assert db.query(DocumentProcessingJob).filter_by(document_id=document_id).count() == 0
    assert client.get("/api/documents", headers=student["headers"]).json() == []


def test_delete_frees_quota_for_reupload(client, student, monkeypatch):
    monkeypatch.setattr(settings, "max_storage_bytes_per_owner", len(PDF_BYTES))
    first = _upload(client, student["headers"])
    assert first.status_code == 201
    assert _upload(client, student["headers"]).status_code == 413  # quota full

    document_id = first.json()["id"]
    assert client.delete(f"/api/documents/{document_id}", headers=student["headers"]).status_code == 204
    assert _upload(client, student["headers"]).status_code == 201, "delete must free quota"


def test_delete_is_owner_only(client, student, teacher, admin):
    uploaded = _upload(client, student["headers"])
    document_id = uploaded.json()["id"]

    assert client.delete(f"/api/documents/{document_id}").status_code == 401
    assert client.delete(f"/api/documents/{document_id}", headers=teacher["headers"]).status_code == 403
    assert client.delete(f"/api/documents/{document_id}", headers=admin["headers"]).status_code == 403
    peer = _new_student(client)
    assert client.delete(f"/api/documents/{document_id}", headers=peer["headers"]).status_code == 404

    listing = client.get("/api/documents", headers=student["headers"])
    assert len(listing.json()) == 1, "document survives denied deletes"
    assert client.delete(f"/api/documents/{document_id}", headers=student["headers"]).status_code == 204


def test_delete_unknown_document_is_404(client, student):
    assert client.delete("/api/documents/999999", headers=student["headers"]).status_code == 404
