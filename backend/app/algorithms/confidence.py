"""Confidence rewards independent evidence types, not repeated self-claims."""
SUPPORTED_SOURCES = {"courses", "projects", "certifications", "internships", "assessments"}
DIVERSITY_BASE_SCORES = {0: 10.0, 1: 35.0, 2: 65.0, 3: 85.0, 4: 95.0, 5: 97.0}
REPEAT_EVIDENCE_BONUS = 15.0

def score(evidence_rows) -> float:
    sources = {row.source_table for row in evidence_rows if row.source_table in SUPPORTED_SOURCES}
    supporting_rows = [row for row in evidence_rows if row.source_table in SUPPORTED_SOURCES]
    base = DIVERSITY_BASE_SCORES[len(sources)]
    return round(min(100.0, base + max(0, len(supporting_rows) - len(sources)) * REPEAT_EVIDENCE_BONUS), 2)

def status(evidence_rows) -> str:
    return "evidence_supported" if any(row.source_table in SUPPORTED_SOURCES for row in evidence_rows) else "claimed"
