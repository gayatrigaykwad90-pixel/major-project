from app.ai.embeddings.embedding_service import get_embedding_service
from app.ai.skill_extraction.extractor import extract_candidates, phrase_windows
from app.ai.skill_extraction.normalizer import NormalizedSkill, normalize


def match_text(text: str, skills: list, use_embeddings: bool = True) -> list[NormalizedSkill]:
    """Emit one highest-confidence review candidate per canonical skill."""
    service = get_embedding_service() if use_embeddings else None
    phrases = [candidate.text for candidate in extract_candidates(text, skills)]
    if service is not None:
        phrases.extend(phrase_windows(text))
    best: dict[int, NormalizedSkill] = {}
    for phrase in phrases:
        match = normalize(phrase, skills, service)
        if match and (match.skill_id not in best or match.confidence > best[match.skill_id].confidence):
            best[match.skill_id] = match
    return sorted(best.values(), key=lambda item: (-item.confidence, item.skill_id))
