"""Pin the JSON shapes that ``frontend/src`` destructures.

Every expected key set below mirrors a component in ``frontend/src/components``
or a state setter in ``App.jsx``. If a service renames a field, the offending
component silently renders "undefined", so these tests fail loudly instead.
"""

from collections.abc import Iterable

GAP_ITEM_KEYS = {
    "skill_id",
    "skill_name",
    "importance",
    "target_proficiency",
    "proficiency",
    "bucket",
}


def _keys(payload) -> set[str]:
    assert isinstance(payload, dict), f"expected an object, got {type(payload).__name__}"
    return set(payload)


def _items_are_subsets(rows: Iterable, expected: set[str]) -> None:
    rows = list(rows)
    assert rows, "expected at least one row to validate the shape of"
    for row in rows:
        assert _keys(row) >= expected, f"missing keys {sorted(expected - _keys(row))}"


def test_careers_are_id_name_description(client, student, reference_data) -> None:
    listing = client.get("/api/careers", headers=student["headers"])
    assert listing.status_code == 200
    _items_are_subsets(listing.json(), {"id", "name", "description"})
    single = client.get(f"/api/careers/{reference_data['career_id']}", headers=student["headers"])
    assert single.status_code == 200
    assert _keys(single.json()) == {"id", "name", "description"}


def test_missing_careers_are_404_not_empty_objects(client, student) -> None:
    assert client.get("/api/careers/999999", headers=student["headers"]).status_code == 404


def test_profile_reports_completion_percentage(client, targeted_student, reference_data) -> None:
    body = client.get("/api/profile", headers=targeted_student["headers"]).json()
    assert _keys(body) == {
        "id",
        "user_id",
        "university",
        "degree",
        "graduation_year",
        "target_career_id",
        "profile_completion_pct",
        "has_education",
        "has_project",
        "has_skills",
        "has_target_career",
        "onboarding_complete",
    }
    # Two of the four completion checks (career target + skill evidence) are met.
    assert body["profile_completion_pct"] == 50
    assert body["target_career_id"] == reference_data["career_id"]


def test_skills_expose_scores_without_raw_evidence(client, targeted_student) -> None:
    body = client.get("/api/skills", headers=targeted_student["headers"]).json()
    _items_are_subsets(body, {"skill_id", "skill_name", "proficiency", "confidence", "status"})
    assert [row["skill_name"] for row in body] == ["Python"]


def test_skill_detail_adds_evidence_rows(client, targeted_student, reference_data) -> None:
    skill_id = reference_data["skill_ids"]["Python"]
    detail = client.get(f"/api/skills/{skill_id}", headers=targeted_student["headers"]).json()
    assert _keys(detail) == {
        "skill_id",
        "skill_name",
        "proficiency",
        "confidence",
        "status",
        "evidence",
    }
    _items_are_subsets(detail["evidence"], {"id", "source_table", "source_id", "strength"})


def test_gap_analysis_wraps_items_and_labels_buckets(
    client, targeted_student, reference_data
) -> None:
    response = client.post(
        "/api/gap-analysis",
        headers=targeted_student["headers"],
        json={"career_id": reference_data["career_id"]},
    )
    assert response.status_code == 200
    body = response.json()
    assert _keys(body) == {"career_id", "items"}
    _items_are_subsets(body["items"], GAP_ITEM_KEYS)
    buckets = {row["bucket"] for row in body["items"]}
    assert buckets <= {"missing", "weak", "moderate", "strong"}
    assert "missing" in buckets, "unstarted FastAPI/PostgreSQL skills should be reported missing"
    python = next(row for row in body["items"] if row["skill_name"] == "Python")
    assert python["bucket"] == "strong" and python["proficiency"] == 0.9


def test_readiness_is_a_scored_object_with_the_same_gap_rows(client, targeted_student) -> None:
    body = client.get("/api/readiness", headers=targeted_student["headers"]).json()
    assert _keys(body) == {"score", "status", "gaps"}
    assert 0 <= body["score"] <= 100
    assert body["status"] in {"not_enough_evidence", "ready", "developing", "early_stage"}
    _items_are_subsets(body["gaps"], GAP_ITEM_KEYS)


def test_learning_path_steps_exactly_match_the_schema(client, targeted_student) -> None:
    """App.jsx renders each step, including its bucket, so the model must declare it."""
    body = client.get("/api/learning-path", headers=targeted_student["headers"]).json()
    assert _keys(body) == {"steps"}
    steps = body["steps"]
    expected = {
        "skill_id",
        "skill_name",
        "proficiency",
        "target_proficiency",
        "importance",
        "priority",
        "bucket",
    }
    _items_are_subsets(steps, expected)
    assert _keys(steps[0]) == expected, "frontend/src/App.jsx renders step.bucket on this screen"
    step_names = {step["skill_name"] for step in steps}
    # The seeded catalogue can add unmet prerequisites (for example, REST APIs
    # for FastAPI) in addition to direct career requirements. Every emitted
    # step must still represent a real gap, and both direct gaps must remain.
    assert {"FastAPI", "PostgreSQL"} <= step_names
    assert "Python" not in step_names, "the mastered Python prerequisite is not a gap"
    assert all(step["proficiency"] < step["target_proficiency"] for step in steps), (
        "only unmet requirements belong in a learning path"
    )
    assert {step["bucket"] for step in steps} <= {"missing", "weak", "moderate", "strong"}
    assert all(step["priority"] >= 0 for step in steps)

    from sqlalchemy import select

    from app.database import SessionLocal
    from app.models.skill import SkillPrerequisite

    positions = {step["skill_id"]: index for index, step in enumerate(steps)}
    with SessionLocal() as db:
        prerequisites = db.scalars(
            select(SkillPrerequisite).where(
                SkillPrerequisite.skill_id.in_(positions),
                SkillPrerequisite.prerequisite_skill_id.in_(positions),
            )
        ).all()
    for edge in prerequisites:
        assert positions[edge.prerequisite_skill_id] < positions[edge.skill_id], (
            "prerequisite skills must precede the skills that depend on them"
        )


def test_recommendations_are_a_plain_list_ranked_by_relevance(client, targeted_student) -> None:
    body = client.get("/api/recommendations", headers=targeted_student["headers"]).json()
    assert isinstance(body, list), "App.jsx maps over the response, so it must not be wrapped"
    _items_are_subsets(
        body, {"id", "title", "url", "resource_type", "description", "skill_ids", "relevance"}
    )
    assert all(0 <= row["relevance"] <= 1 for row in body)
    relevance_scores = [row["relevance"] for row in body]
    assert relevance_scores == sorted(relevance_scores, reverse=True)


def test_curriculum_gap_wraps_gaps_for_the_app_setter(client, targeted_student) -> None:
    body = client.get("/api/curriculum-gap", headers=targeted_student["headers"]).json()
    assert _keys(body) == {"gaps"}
    _items_are_subsets(
        body["gaps"], {"skill_id", "skill_name", "importance", "target_proficiency", "reason"}
    )
    assert "Python" not in {row["skill_name"] for row in body["gaps"]}, (
        "the fixture course covers Python, so it must not be reported as a curriculum gap"
    )


def test_progress_lifecycle_returns_full_timestamps(
    client, targeted_student, reference_data
) -> None:
    headers = targeted_student["headers"]
    created = client.post(
        "/api/progress", headers=headers, json={"resource_id": reference_data["resource_id"]}
    )
    assert created.status_code == 201
    body = created.json()
    assert _keys(body) == {"id", "student_id", "resource_id", "status", "created_at", "updated_at"}
    assert body["status"] == "not_started"

    listing = client.get("/api/progress", headers=headers).json()
    assert [row["id"] for row in listing] == [body["id"]]

    updated = client.put(
        f"/api/progress/{body['id']}", headers=headers, json={"status": "completed"}
    )
    assert updated.status_code == 200 and updated.json()["status"] == "completed"


def test_what_if_simulation_reports_the_delta(client, targeted_student, reference_data) -> None:
    fastapi_id = reference_data["skill_ids"]["FastAPI"]
    response = client.post(
        "/api/what-if",
        headers=targeted_student["headers"],
        json={"improvements": {str(fastapi_id): 1.0}},
    )
    assert response.status_code == 200
    body = response.json()
    assert _keys(body) == {"current_score", "simulated_score", "delta", "gaps"}
    assert body["simulated_score"] > body["current_score"]
    assert body["delta"] == round(body["simulated_score"] - body["current_score"], 2)
    _items_are_subsets(body["gaps"], GAP_ITEM_KEYS)


def test_admin_analytics_shape(client, admin, teacher, targeted_student, monkeypatch) -> None:
    # The fixtures leave the untargeted cohort (profiles without a career) at
    # four people, so complementary suppression would hide both breakdowns and
    # there would be no rows left to shape-check. The suppression direction is
    # covered by tests/integration/test_admin_privacy.py; this contract test
    # owns the payload shapes, so force the cohort gate open here.
    from app.api.routes import admin as admin_routes

    monkeypatch.setattr(admin_routes, "_career_cohorts_reportable", lambda _db: True)
    overview = client.get("/api/admin/analytics/overview", headers=admin["headers"]).json()
    assert _keys(overview) == {
        "total_students",
        "total_teachers",
        "total_classrooms",
        "total_careers",
        "total_skills",
        "total_resources",
        "pending_enrollment_requests",
        "career_distribution",
    }
    assert overview["total_students"] is None or overview["total_students"] >= 5
    assert (
        overview["total_teachers"] >= 1
    )  # the teacher fixture is an account with the teacher role
    assert overview["total_classrooms"] >= 0
    assert isinstance(overview["total_careers"], int)
    assert isinstance(overview["total_skills"], int)
    assert isinstance(overview["total_resources"], int)
    assert isinstance(overview["pending_enrollment_requests"], int)
    _items_are_subsets(overview["career_distribution"], {"career_name", "student_count"})

    careers = client.get("/api/admin/analytics/careers", headers=admin["headers"]).json()
    _items_are_subsets(
        careers,
        {
            "career_id",
            "career_name",
            "target_student_count",
            "average_readiness",
            "common_missing_skills",
        },
    )
    for career in careers:
        for skill in career["common_missing_skills"]:
            assert {"skill_name", "student_count"} <= _keys(skill)


def test_admin_classroom_stats_stay_aggregate(client, admin, teacher, student) -> None:
    """Admin rows carry class sizes only — never student or user identifiers (access-control.md)."""
    from uuid import uuid4

    from sqlalchemy import select

    from app.database import SessionLocal
    from app.models.classroom import Classroom
    from app.models.student import StudentProfile
    from app.models.user import User

    with SessionLocal() as db:
        owner = db.scalar(select(User).where(User.email == teacher["email"]))
        profile = db.scalar(
            select(StudentProfile)
            .join(User, User.id == StudentProfile.user_id)
            .where(User.email == student["email"])
        )
        room = Classroom(name=f"Contract Class {uuid4().hex[:6]}", teacher_user_id=owner.id)
        db.add(room)
        db.flush()
        profile.classroom_id = room.id
        db.commit()

    rows = client.get("/api/admin/analytics/classrooms", headers=admin["headers"]).json()
    assert isinstance(rows, list)
    # A complete breakdown may be empty when any class has fewer than five
    # learners; every returned row must satisfy the backend privacy threshold.
    if rows:
        _items_are_subsets(rows, {"classroom_id", "name", "student_count"})
    for row in rows:
        assert row["student_count"] >= 5
        assert _keys(row) == {"classroom_id", "name", "student_count"}, (
            "admin classroom stats must stay aggregate — no student or user fields"
        )


def test_teacher_roster_is_empty_without_a_classroom(client, teacher) -> None:
    """An unassigned student must not leak into a roster; App.jsx renders this list."""
    assert client.get("/api/teacher/students", headers=teacher["headers"]).json() == []


def test_skill_graph_uses_visjs_source_and_target(client, student) -> None:
    body = client.get("/api/graph/skills", headers=student["headers"]).json()
    assert _keys(body) == {"nodes", "edges"}
    for edge in body["edges"]:
        assert {"source", "target", "type"} <= _keys(edge)


def test_health_probe_stays_public_and_wrapped(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert _keys(response.json()) >= {"status"}
