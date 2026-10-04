import pytest

from app.algorithms.recommendation import rank


def test_rank_weights_coverage_and_deterministic_ties() -> None:
    gaps = [
        {"skill_id": 1, "target_proficiency": 1, "proficiency": 0, "importance": 2},
        {"skill_id": 2, "target_proficiency": 1, "proficiency": 0, "importance": 1},
    ]
    rows = rank(gaps, [
        {"id": 1, "title": "Both", "skill_ids": [1, 2]},
        {"id": 2, "title": "One", "skill_ids": [1]},
        {"id": 3, "title": "Other", "skill_ids": [99]},
    ])
    assert [row["id"] for row in rows] == [1, 2]
    assert rows[0]["relevance"] == 1.0
    assert rows[1]["relevance"] == pytest.approx(2 / 3, abs=0.0001)


def test_rank_respects_limit_and_rejects_negative_limit() -> None:
    gaps = [{"skill_id": 1, "target_proficiency": 1, "proficiency": 0}]
    resources = [{"id": i, "title": str(i), "skill_ids": [1]} for i in range(3)]
    assert len(rank(gaps, resources, limit=1)) == 1
    with pytest.raises(ValueError):
        rank(gaps, resources, limit=-1)


def test_rank_returns_empty_when_there_are_no_gaps() -> None:
    assert rank([], [{"id": 1, "skill_ids": [1]}]) == []
