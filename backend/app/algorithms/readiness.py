"""Career readiness aggregation on the project's 0–1 proficiency scale."""


def score(gaps: list[dict]) -> float:
    """Weighted percentage of career requirements met."""
    total_weight = earned = 0.0
    for item in gaps:
        target = max(0.0, float(item.get("target_proficiency", 0.0)))
        weight = max(0.0, float(item.get("importance", 1.0)))
        proficiency = min(1.0, max(0.0, float(item.get("proficiency", 0.0))))
        total_weight += weight
        earned += weight * (1.0 if target == 0 else min(1.0, proficiency / target))
    return round(100.0 * earned / total_weight, 2) if total_weight else 0.0


def status(value: float, *, has_evidence: bool = True) -> str:
    if not has_evidence:
        return "not_enough_evidence"
    if value >= 80:
        return "ready"
    if value >= 50:
        return "developing"
    return "early_stage"
