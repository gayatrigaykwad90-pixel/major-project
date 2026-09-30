from types import SimpleNamespace

from app.ai.skill_extraction.matcher import match_text

SKILLS = [
    SimpleNamespace(id=1, name="Python", aliases=["Python 3"]),
    SimpleNamespace(id=2, name="SQL", aliases=["Structured Query Language"]),
    SimpleNamespace(id=3, name="Excel", aliases=["MS Excel", "Microsoft Excel"]),
    SimpleNamespace(id=4, name="Statistics", aliases=["statistical analysis"]),
]


def _names(text: str) -> set[str]:
    matches = match_text(text, SKILLS, use_embeddings=False)
    by_id = {skill.id: skill.name for skill in SKILLS}
    return {by_id[match.skill_id] for match in matches}


def test_resume_keywords_and_aliases_normalize_without_duplicates() -> None:
    extracted = _names("Rahul used Python, SQL, MS Excel, Microsoft Excel, and statistics for analysis.")
    assert extracted == {"Python", "SQL", "Excel", "Statistics"}


def test_small_labeled_set_precision_and_recall() -> None:
    labeled = [
        ("Python and SQL developer", {"Python", "SQL"}),
        ("Advanced MS Excel and statistical analysis", {"Excel", "Statistics"}),
        ("Python experience with Excel dashboards", {"Python", "Excel"}),
    ]
    true_positive = predicted_total = expected_total = 0
    for text, expected in labeled:
        predicted = _names(text)
        true_positive += len(predicted & expected)
        predicted_total += len(predicted)
        expected_total += len(expected)
    precision = true_positive / predicted_total
    recall = true_positive / expected_total
    assert precision == 1.0
    assert recall == 1.0
