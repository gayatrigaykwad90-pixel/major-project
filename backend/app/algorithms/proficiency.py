"""Evidence-weighted proficiency scoring (0–100).

Tune these constants from evaluation data; callers never embed source weights.
"""
EVIDENCE_WEIGHTS = {
    "documents": 15.0,   # a resume claim requires later corroboration
    "courses": 40.0,
    "projects": 35.0,
    "certifications": 50.0,
    "internships": 60.0,
}
DEFAULT_EVIDENCE_WEIGHT = 10.0

def score(evidence_rows) -> float:
    total = sum(EVIDENCE_WEIGHTS.get(row.source_table, DEFAULT_EVIDENCE_WEIGHT) * float(row.strength)
                for row in evidence_rows)
    return round(min(total, 100.0), 2)
