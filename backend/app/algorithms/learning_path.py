"""Prerequisite-aware ordering for career skill gaps."""


def plan(gaps: list[dict], prerequisites: list[dict], *, limit: int = 30) -> list[dict]:
    """Return unmet skills in prerequisite-first order, breaking cycles safely."""
    if limit < 0:
        raise ValueError("limit must not be negative")
    by_id = {int(row["skill_id"]): dict(row) for row in gaps}
    priority = {}
    for skill_id, row in by_id.items():
        deficit = max(0.0, float(row.get("target_proficiency", 0)) - float(row.get("proficiency", 0)))
        if deficit:
            priority[skill_id] = deficit * max(0.0, float(row.get("importance", 1)))
    edges = {sid: set() for sid in priority}
    for row in prerequisites:
        dependent, prerequisite = int(row["skill_id"]), int(row["prerequisite_skill_id"])
        if dependent in priority and prerequisite in priority:
            edges[dependent].add(prerequisite)
    ordered, remaining = [], set(priority)
    while remaining:
        ready = [sid for sid in remaining if not (edges[sid] & remaining)]
        if not ready:
            ready = [max(remaining, key=lambda sid: (priority[sid], -sid))]
        ready.sort(key=lambda sid: (-priority[sid], sid))
        for sid in ready:
            remaining.remove(sid)
            ordered.append({**by_id[sid], "priority": round(priority[sid], 4)})
    return ordered[:limit]
