from functools import lru_cache


class EmbeddingService:
    """Lazy MiniLM wrapper; the API remains usable when ML dependencies are absent."""
    model_name = "all-MiniLM-L6-v2"

    def __init__(self):
        self._model = None
        self._skill_cache: dict[tuple[tuple[int, str], ...], object] = {}

    def _load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed(self, texts: list[str]):
        return self._load().encode(texts, normalize_embeddings=True)

    def skill_embeddings(self, skills: list):
        key = tuple((skill.id, skill.name) for skill in skills)
        if key not in self._skill_cache:
            self._skill_cache[key] = self.embed([skill.name for skill in skills])
        return self._skill_cache[key]


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()
