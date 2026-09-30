def best_skill_match(phrase: str, skills: list, embedding_service) -> tuple[object | None, float]:
    """Return the highest cosine match. Embeddings are normalized by the service."""
    if not skills:
        return None, 0.0
    try:
        candidate = embedding_service.embed([phrase])[0]
        embeddings = embedding_service.skill_embeddings(skills)
    except Exception:
        # Model download/device errors must never prevent deterministic extraction.
        return None, 0.0
    scores = embeddings @ candidate
    index = int(scores.argmax())
    return skills[index], float(scores[index])
