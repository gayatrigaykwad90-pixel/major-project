def bucket(proficiency: float, target: float) -> str:
    """Classify a percent-scored observed skill against a 0–1 career target."""
    observed = max(0.0, float(proficiency)) / 100.0
    ratio = observed / target if target > 0 else 1.0
    if observed == 0:
        return "missing"
    if ratio < 0.5:
        return "weak"
    if ratio < 0.85:
        return "moderate"
    return "strong"


def analyze(required: list[dict], observed: dict[int, float]) -> list[dict]:
    """Return requirements with proficiency normalized to the target 0–1 scale."""
    result = []
    for item in required:
        raw = max(0.0, float(observed.get(item["skill_id"], 0.0)))
        proficiency = round(min(100.0, raw) / 100.0, 4)
        result.append({**item, "proficiency": proficiency,
                       "bucket": bucket(raw, float(item["target_proficiency"]))})
    return result
