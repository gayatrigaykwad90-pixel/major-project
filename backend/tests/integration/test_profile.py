from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def _register(client: TestClient, label: str) -> dict[str, str]:
    response = client.post("/api/auth/register", json={
        "email": f"{label.lower().replace(' ', '-')}-{uuid4().hex}@example.com",
        "password": "secure-password", "full_name": label,
    })
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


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
