"""Metrics for prerequisite-aware learning path quality."""
from __future__ import annotations
from collections.abc import Sequence

def prerequisite_ordering(path: Sequence, prerequisites: dict) -> float:
    """Fraction of prerequisite edges whose prerequisite appears before its dependent."""
    positions={skill:i for i,skill in enumerate(path)};edges=[];valid=0
    for skill,required in prerequisites.items():
        for prerequisite in required:
            if skill in positions and prerequisite in positions:
                edges.append((prerequisite,skill))
                valid += positions[prerequisite] < positions[skill]
    return valid/len(edges) if edges else 1.0

def goal_coverage(path: Sequence, goals: Sequence) -> float:
    goals=set(goals)
    return len(goals & set(path))/len(goals) if goals else 1.0

def duplicate_rate(path: Sequence) -> float:
    return 1-len(set(path))/len(path) if path else 0.0

def evaluate_learning_path(path: Sequence, goals: Sequence, prerequisites: dict) -> dict[str,float]:
    return {"goal_coverage":goal_coverage(path,goals),"prerequisite_ordering":prerequisite_ordering(path,prerequisites),"duplicate_rate":duplicate_rate(path)}
