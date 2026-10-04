from types import SimpleNamespace

from app.algorithms.confidence import score as confidence_score
from app.algorithms.confidence import status
from app.algorithms.proficiency import score as proficiency_score


def evidence(source: str, strength: float = 1.0):
    return SimpleNamespace(source_table=source, strength=strength)


def test_mixed_evidence_strength_groundwork() -> None:
    python = [evidence("courses"), evidence("projects"), evidence("projects")]
    statistics = [evidence("courses")]
    claimed = [evidence("documents", 0.8)]

    assert proficiency_score(python) == 100.0
    assert confidence_score(python) == 80.0
    assert status(python) == "evidence_supported"

    assert proficiency_score(statistics) == 40.0
    assert confidence_score(statistics) == 35.0
    assert status(statistics) == "evidence_supported"

    assert status(claimed) == "claimed"
    assert proficiency_score(claimed) == 12.0
