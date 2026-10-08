"""Deterministic assessment grading.

Rule-based arithmetic only — no model, no LLM, no learned weights. Given the
questions and the submitted option indexes, the result is fully reproducible:
per-question correctness, marks earned, totals, percentage, and the
pass/fail verdict against the assessment's passing score.
"""


def grade(questions: list[dict], submitted: dict[int, int], passing_score: float) -> dict:
    """Grade one attempt.

    ``questions`` are dicts with ``id``, ``correct_option`` and ``marks``.
    ``submitted`` maps question id → chosen option index (missing = unanswered).
    Returns raw/max totals, percentage, pass verdict and per-question results.
    """
    results = []
    raw_score = 0.0
    max_score = 0.0
    for question in questions:
        marks = float(question["marks"])
        max_score += marks
        chosen = submitted.get(question["id"])
        correct = chosen is not None and int(chosen) == int(question["correct_option"])
        earned = marks if correct else 0.0
        raw_score += earned
        results.append({
            "question_id": question["id"],
            "chosen_option": chosen,
            "is_correct": correct,
            "marks_awarded": earned,
        })
    percentage = round(100.0 * raw_score / max_score, 2) if max_score > 0 else 0.0
    return {
        "raw_score": round(raw_score, 2),
        "max_score": round(max_score, 2),
        "percentage": percentage,
        "passed": max_score > 0 and percentage >= float(passing_score),
        "results": results,
    }


def difficulty_breakdown(questions: list[dict], results: list[dict]) -> dict:
    """Aggregate percentage earned per difficulty bucket (easy/medium/hard)."""
    earned: dict[str, float] = {}
    possible: dict[str, float] = {}
    by_id = {q["id"]: q for q in questions}
    for row in results:
        question = by_id.get(row["question_id"])
        if question is None:
            continue
        bucket = question.get("difficulty") or "medium"
        earned[bucket] = earned.get(bucket, 0.0) + float(row["marks_awarded"])
        possible[bucket] = possible.get(bucket, 0.0) + float(question["marks"])
    return {
        bucket: round(100.0 * earned[bucket] / possible[bucket], 2) if possible[bucket] else 0.0
        for bucket in sorted(possible)
    }
