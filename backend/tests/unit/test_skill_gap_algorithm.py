import pytest

from app.algorithms.skill_gap import analyze, bucket


@pytest.mark.parametrize(
    ("proficiency", "target", "expected"),
    [
        (0, 1.0, "missing"),
        (20, 1.0, "weak"),
        (50, 1.0, "moderate"),
        (84, 1.0, "moderate"),
        (85, 1.0, "strong"),
        (100, 1.0, "strong"),
    ],
)
def test_bucket_classifies_skill_levels(proficiency, target, expected):
    assert bucket(proficiency, target) == expected


def test_analyze_normalizes_and_preserves_skill_data():
    required = [
        {
            "skill_id": 1,
            "target_proficiency": 0.8,
            "importance": 2,
        },
        {
            "skill_id": 2,
            "target_proficiency": 1.0,
            "importance": 1,
        },
    ]

    result = analyze(required, {1: 60, 2: 120})

    assert result[0]["proficiency"] == 0.6
    assert result[0]["bucket"] == "moderate"
    assert result[0]["importance"] == 2

    assert result[1]["proficiency"] == 1.0
    assert result[1]["bucket"] == "strong"


def test_analyze_treats_unobserved_skill_as_missing():
    result = analyze(
        [{"skill_id": 10, "target_proficiency": 0.7}],
        {},
    )

    assert result[0]["proficiency"] == 0.0
    assert result[0]["bucket"] == "missing"
