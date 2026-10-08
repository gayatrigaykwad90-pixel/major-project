import json

import pytest

from app.core.rate_limit import ai_coach_rate_limiter


@pytest.fixture(autouse=True)
def reset_ai_coach_rate_limiter():
    ai_coach_rate_limiter.clear()
    yield
    ai_coach_rate_limiter.clear()


class FakeLLM:
    configured = True

    def __init__(self, raw=None, error=None):
        self.raw = raw
        self.error = error
        self.messages = None
        self.temperature = None

    def chat(self, messages, temperature=0.0):
        self.messages = messages
        self.temperature = temperature
        if self.error:
            raise self.error
        if self.raw is not None:
            return self.raw
        provider_context = json.loads(messages[1]["content"])["student_context"]
        first = provider_context["learn_first"]
        skill = first["skill"] if first else None
        return json.dumps(
            {
                "answer": f"{skill or 'No skill'} is first in your deterministic learning path.",
                "referenced_skills": [skill] if skill else [],
                "suggested_actions": ["Review the matching learning resource."] if skill else [],
            }
        )


def install_fake(monkeypatch, fake):
    from app.services import ai_coach_service

    monkeypatch.setattr(ai_coach_service, "LLMClient", lambda: fake)


def test_student_coach_receives_owned_context_and_returns_deterministic_first(
    client, targeted_student, reference_data, monkeypatch
):
    fake = FakeLLM()
    install_fake(monkeypatch, fake)
    response = client.post(
        "/api/ai/coach",
        headers=targeted_student["headers"],
        json={"message": "What should I learn first?"},
    )

    assert response.status_code == 200, response.text
    expected_path = client.get("/api/learning-path", headers=targeted_student["headers"]).json()[
        "steps"
    ]
    assert response.json()["learn_first"]["skill"] == expected_path[0]["skill_name"]
    provider_context = json.loads(fake.messages[1]["content"])
    context = provider_context["student_context"]
    assert context["target_career"] == "Contract Backend Engineer"
    assert context["readiness"]["status"]
    assert context["skill_gaps"]
    assert context["learn_first"]["skill"] == expected_path[0]["skill_name"]
    assert context["learning_sequence"]
    assert context["relevant_evidence"]
    assert "student_id" not in provider_context and "user_id" not in provider_context
    assert (
        targeted_student["headers"]["Authorization"].split()[1] not in fake.messages[1]["content"]
    )
    assert fake.temperature == 0.0
    assert response.json()["referenced_skills"] == [expected_path[0]["skill_name"]]
    assert response.json()["suggested_actions"]
    assert "system_prompt" not in response.json()


def test_ai_coach_requires_authentication_and_student_role(client, student, teacher, admin):
    assert client.post("/api/ai/coach", json={"message": "What next?"}).status_code == 401
    assert (
        client.post(
            "/api/ai/coach", headers=teacher["headers"], json={"message": "What next?"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/ai/coach", headers=admin["headers"], json={"message": "What next?"}
        ).status_code
        == 403
    )


def test_student_id_is_rejected_and_never_used_to_select_context(client, student):
    response = client.post(
        "/api/ai/coach",
        headers=student["headers"],
        json={"message": "What next?", "student_id": 987654},
    )
    assert response.status_code == 422


def test_ai_coach_returns_controlled_error_when_unconfigured(client, student, monkeypatch):
    fake = FakeLLM()
    fake.configured = False
    install_fake(monkeypatch, fake)

    response = client.post(
        "/api/ai/coach", headers=student["headers"], json={"message": "What next?"}
    )

    assert response.status_code == 503
    assert response.json()["error_code"] == "AI_COACH_UNAVAILABLE"
    assert "recommendations are still available" in response.json()["detail"]


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        '{"answer":"ok","referenced_skills":["Invented skill"],"suggested_actions":[]}',
        '{"answer":"","referenced_skills":[],"suggested_actions":[]}',
    ],
)
def test_ai_coach_rejects_malformed_or_ungrounded_provider_output(
    client, student, monkeypatch, raw
):
    install_fake(monkeypatch, FakeLLM(raw=raw))

    response = client.post(
        "/api/ai/coach", headers=student["headers"], json={"message": "What next?"}
    )

    assert response.status_code == 503
    assert response.json()["error_code"] == "AI_COACH_UNAVAILABLE"


def test_ai_coach_provider_failure_does_not_leak_provider_error(
    client, student, monkeypatch, caplog
):
    secret = "provider-test-secret-not-for-output"
    install_fake(monkeypatch, FakeLLM(error=RuntimeError(f"failed using {secret}")))

    response = client.post(
        "/api/ai/coach", headers=student["headers"], json={"message": "What next?"}
    )

    assert response.status_code == 503
    assert secret not in response.text
    assert secret not in caplog.text


def test_ai_coach_rate_limits_per_authenticated_user(client, student, monkeypatch):
    from app.services import ai_coach_service

    monkeypatch.setattr(ai_coach_rate_limiter, "attempts", 1)
    fake = FakeLLM()
    monkeypatch.setattr(ai_coach_service, "LLMClient", lambda: fake)

    first = client.post("/api/ai/coach", headers=student["headers"], json={"message": "What next?"})
    second = client.post("/api/ai/coach", headers=student["headers"], json={"message": "Why?"})

    assert first.status_code == 200
    assert second.status_code == 429
