from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import register


def _register(client: TestClient, label: str) -> dict[str, str]:
    account = register(client, email=f"{label.lower().replace(' ', '-')}-{uuid4().hex}@example.com", full_name=label)
    return account["headers"]


def test_profile_subresources_are_scoped_and_validated() -> None:
    with TestClient(app) as client:
        student_a, student_b = _register(client, "Student A"), _register(client, "Student B")
        education = client.post("/api/profile/education", headers=student_a, json={
            "institution": "Demo University", "degree": "B.Tech", "start_date": "2023-08-01", "end_date": "2027-05-30",
        })
        assert education.status_code == 201
        education_id = education.json()["id"]
        assert client.post("/api/profile/projects", headers=student_a, json={
            "title": "EduGraph API", "description": "A portfolio service",
        }).status_code == 201
        assert client.post("/api/profile/certifications", headers=student_a, json={
            "name": "Python Fundamentals", "issuer": "EduGraph Academy",
        }).status_code == 201
        assert client.post("/api/profile/internships", headers=student_a, json={
            "company": "Example Labs", "role": "Intern", "start_date": "2025-06-01", "end_date": "2025-08-01",
        }).status_code == 201

        assert len(client.get("/api/profile/education", headers=student_a).json()) == 1
        assert len(client.get("/api/profile/projects", headers=student_a).json()) == 1
        assert len(client.get("/api/profile/certifications", headers=student_a).json()) == 1
        assert len(client.get("/api/profile/internships", headers=student_a).json()) == 1

        # Student B gets only their own profile resources.
        assert client.get("/api/profile/education", headers=student_b).json() == []
        assert client.put(f"/api/profile/education/{education_id}", headers=student_b, json={
            "institution": "Attempted Takeover",
        }).status_code == 404
        invalid_dates = client.post("/api/profile/internships", headers=student_a, json={
            "company": "Bad Dates Inc.", "start_date": "2025-08-01", "end_date": "2025-06-01",
        })
        assert invalid_dates.status_code == 422

        profile = client.get("/api/profile", headers=student_a)
        assert profile.status_code == 200
        # education + project; skills and target career are intentionally absent.
        assert profile.json()["profile_completion_pct"] == 50


def test_onboarding_completion_uses_saved_records_and_claims_are_not_mastery(client, student, reference_data):
    headers = student["headers"]
    initial = client.get("/api/profile", headers=headers).json()
    assert initial["onboarding_complete"] is False
    assert initial["profile_completion_pct"] == 0

    # Profile dates alone cannot satisfy the education-record step.
    updated_profile = client.put("/api/profile", headers=headers, json={"graduation_year": 2028})
    assert updated_profile.status_code == 200
    assert updated_profile.json()["has_education"] is False
    assert updated_profile.json()["profile_completion_pct"] == 0

    bad_education = client.post("/api/profile/education", headers=headers, json={"institution": ""})
    assert bad_education.status_code == 422
    assert client.get("/api/profile", headers=headers).json()["onboarding_complete"] is False

    education = client.post("/api/profile/education", headers=headers, json={
        "institution": "Example University", "degree": "BSc",
    })
    assert education.status_code == 201
    project = client.post("/api/profile/projects", headers=headers, json={
        "title": "Portfolio site", "description": "A documented learning project",
    })
    assert project.status_code == 201
    after_records = client.get("/api/profile", headers=headers).json()
    assert after_records["has_education"] is True
    assert after_records["has_project"] is True
    assert after_records["profile_completion_pct"] == 50
    assert after_records["onboarding_complete"] is False

    skill_id = reference_data["skill_ids"]["Python"]
    invalid_claim = client.post("/api/skills/claims", headers=headers, json={"skill_ids": [skill_id, 999999]})
    assert invalid_claim.status_code == 404
    after_failed_claim = client.get("/api/profile", headers=headers).json()
    assert after_failed_claim["has_skills"] is False
    assert after_failed_claim["profile_completion_pct"] == 50

    claim = client.post("/api/skills/claims", headers=headers, json={"skill_ids": [skill_id]})
    assert claim.status_code == 200, claim.text
    assert claim.json()[0]["status"] == "claimed"
    repeated_claim = client.post("/api/skills/claims", headers=headers, json={"skill_ids": [skill_id]})
    assert repeated_claim.status_code == 200
    assert len(repeated_claim.json()) == 1
    detail = client.get(f"/api/skills/{skill_id}", headers=headers).json()
    assert detail["status"] == "claimed"
    assert detail["proficiency"] == 0
    assert detail["evidence"][0]["source_table"] == "student_claims"
    after_skills = client.get("/api/profile", headers=headers).json()
    assert after_skills["has_skills"] is True
    assert after_skills["profile_completion_pct"] == 75
    assert after_skills["onboarding_complete"] is False

    career = client.put("/api/profile", headers=headers, json={
        "target_career_id": reference_data["career_id"],
    })
    assert career.status_code == 200
    completed = client.get("/api/profile", headers=headers).json()
    assert completed["has_target_career"] is True
    assert completed["profile_completion_pct"] == 100
    assert completed["onboarding_complete"] is True
