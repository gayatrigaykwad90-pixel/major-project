from dataclasses import dataclass

from app.ai.embeddings.similarity import best_skill_match


@dataclass(frozen=True)
class NormalizedSkill:
    skill_id: int
    matched_text: str
    confidence: float
    match_type: str

def normalize(phrase: str, skills: list, embedding_service=None, threshold: float = 0.78) -> NormalizedSkill | None:
    """Canonical name, then alias, then semantic similarity—always in that order."""
    folded = phrase.strip().casefold()
    for skill in skills:
        if skill.name.casefold() == folded:
            return NormalizedSkill(skill.id, phrase, 1.0, "canonical")
    for skill in skills:
        if any(alias.casefold() == folded for alias in (skill.aliases or [])):
            return NormalizedSkill(skill.id, phrase, 0.98, "alias")
    if embedding_service is not None:
        skill, confidence = best_skill_match(phrase, skills, embedding_service)
        if skill is not None and confidence >= threshold:
            return NormalizedSkill(skill.id, phrase, confidence, "embedding")
    return None
