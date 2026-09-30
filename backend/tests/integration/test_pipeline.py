from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app


def _pdf_bytes(text: str) -> bytes:
    fitz = pytest.importorskip("fitz")
    document = fitz.open()
    document.new_page().insert_text((72, 72), text)
    payload = document.tobytes()
    document.close()
    return payload


def test_resume_upload_extracts_and_cleans_text() -> None:
    with TestClient(app) as client:
        registration = client.post("/api/auth/register", json={
            "email": f"resume-{uuid4().hex}@example.com",
            "password": "secure-password", "full_name": "Resume Student",
        })
        headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
        upload = client.post("/api/documents/upload", headers=headers, files={
            "file": ("resume.pdf", _pdf_bytes("Rahul Sharma\nPython   FastAPI   PostgreSQL"), "application/pdf")
        })
        assert upload.status_code == 201
        job = upload.json()["job"]
        assert job["status"] == "completed"
        assert "Python FastAPI PostgreSQL" in job["extracted_text"]

        documents = client.get("/api/documents", headers=headers)
        assert documents.status_code == 200
        assert len(documents.json()) == 1
        assert documents.json()[0]["job"]["extracted_text"] == job["extracted_text"]


def test_empty_upload_is_rejected() -> None:
    with TestClient(app) as client:
        registration = client.post("/api/auth/register", json={
            "email": f"empty-{uuid4().hex}@example.com",
            "password": "secure-password", "full_name": "Empty Resume Student",
        })
        result = client.post("/api/documents/upload", headers={
            "Authorization": f"Bearer {registration.json()['access_token']}"
        }, files={"file": ("empty.pdf", b"", "application/pdf")})
        assert result.status_code == 400
        assert result.json()["error_code"] == "EMPTY_FILE"
