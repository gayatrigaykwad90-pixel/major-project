from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import register


def _pdf_bytes(text: str) -> bytes:
    fitz = pytest.importorskip("fitz")
    document = fitz.open()
    document.new_page().insert_text((72, 72), text)
    payload = document.tobytes()
    document.close()
    return payload


def test_resume_upload_extracts_and_cleans_text() -> None:
    with TestClient(app) as client:
        account = register(client, email=f"resume-{uuid4().hex}@example.com", full_name="Resume Student")
        headers = account["headers"]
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


def test_resume_skill_suggestions_require_review_before_becoming_claimed_evidence(reference_data) -> None:
    with TestClient(app) as client:
        account = register(client, email=f"resume-review-{uuid4().hex}@example.com", full_name="Resume Review Student")
        headers = account["headers"]
        upload = client.post("/api/documents/upload", headers=headers, files={
            "file": ("resume.pdf", _pdf_bytes("Python FastAPI"), "application/pdf")
        })
        assert upload.status_code == 201, upload.text
        document_id = upload.json()["id"]
        suggestions = client.post("/api/skills/extract", headers=headers,
                                  json={"document_id": document_id})
        assert suggestions.status_code == 200, suggestions.text
        python = next(row for row in suggestions.json() if row["skill_id"] == reference_data["skill_ids"]["Python"])
        assert python["skill_name"] == "Python"
        assert client.get("/api/skills", headers=headers).json() == []

        committed = client.post("/api/skills/commit", headers=headers, json={
            "document_id": document_id, "candidates": [python],
        })
        assert committed.status_code == 200, committed.text
        skill = client.get(f"/api/skills/{python['skill_id']}", headers=headers).json()
        assert skill["status"] == "claimed"
        assert skill["proficiency"] < 100
        assert skill["evidence"][0]["source_table"] == "documents"


def test_empty_upload_is_rejected() -> None:
    with TestClient(app) as client:
        account = register(client, email=f"empty-{uuid4().hex}@example.com", full_name="Empty Resume Student")
        result = client.post("/api/documents/upload", headers={
            "Authorization": account["headers"]["Authorization"]
        }, files={"file": ("empty.pdf", b"", "application/pdf")})
        assert result.status_code == 400
        assert result.json()["error_code"] == "EMPTY_FILE"
