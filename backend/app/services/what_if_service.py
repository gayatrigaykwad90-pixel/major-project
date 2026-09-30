"""Non-persistent readiness simulation for hypothetical skill improvements."""
from sqlalchemy.orm import Session

from app.algorithms.readiness import score
from app.services.gap_analysis_service import gap_analysis
from app.services.profile_service import get_profile


def simulate(db: Session, user_id: int, improvements: dict[int, float]) -> dict:
    profile = get_profile(db, user_id)
    if profile.target_career_id is None:
        return {"current_score": 0.0, "simulated_score": 0.0, "delta": 0.0, "gaps": []}
    gaps = gap_analysis(db, profile.id, profile.target_career_id)
    current = score(gaps)
    known_skills = {item["skill_id"] for item in gaps}
    unknown = set(improvements) - known_skills
    if unknown:
        raise ValueError(f"skill IDs are not required by the selected career: {sorted(unknown)}")
    simulated = []
    for item in gaps:
        updated = dict(item)
        if item["skill_id"] in improvements:
            value = float(improvements[item["skill_id"]])
            if not 0.0 <= value <= 1.0:
                raise ValueError("simulated proficiency must be between 0 and 1")
            updated["proficiency"] = max(float(item["proficiency"]), value)
        simulated.append(updated)
    result = score(simulated)
    return {"current_score": current, "simulated_score": result,
            "delta": round(result - current, 2), "gaps": simulated}
