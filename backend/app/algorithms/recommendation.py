"""Deterministic resource ranking against a learner's skill gaps."""


def rank(gaps: list[dict], resources: list[dict], *, limit: int = 10) -> list[dict]:
    """Rank resources by weighted coverage of unmet career skills."""
    if limit < 0:
        raise ValueError("limit must not be negative")
    unmet = {}
    for gap in gaps:
        skill_id = int(gap["skill_id"])
        deficit = max(0.0, float(gap.get("target_proficiency", 0.0)) - float(gap.get("proficiency", 0.0)))
        weight = max(0.0, float(gap.get("importance", 1.0)))
        if deficit and weight:
            unmet[skill_id] = deficit * weight
    denominator = sum(unmet.values())
    ranked = []
    for resource in resources:
        covered = sorted(set(map(int, resource.get("skill_ids", ()))) & unmet.keys())
        relevance = sum(unmet[sid] for sid in covered) / denominator if denominator else 0.0
        if covered:
            ranked.append({**resource, "skill_ids": covered, "relevance": round(relevance, 4)})
    ranked.sort(key=lambda row: (-row["relevance"], str(row.get("title", "")).casefold(), row.get("id", 0)))
    return ranked[:limit]
