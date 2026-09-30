from app.algorithms.readiness import score, status


def test_weighted_readiness_uses_requirement_importance() -> None:
    assert score([
        {"target_proficiency": 1.0, "proficiency": 1.0, "importance": 3},
        {"target_proficiency": 1.0, "proficiency": 0.0, "importance": 1},
    ]) == 75.0


def test_readiness_handles_empty_and_zero_target() -> None:
    assert score([]) == 0.0
    assert score([{"target_proficiency": 0, "proficiency": 0, "importance": 1}]) == 100.0


def test_readiness_status_thresholds_and_evidence() -> None:
    assert status(80) == "ready"
    assert status(50) == "developing"
    assert status(49.99) == "early_stage"
    assert status(100, has_evidence=False) == "not_enough_evidence"
