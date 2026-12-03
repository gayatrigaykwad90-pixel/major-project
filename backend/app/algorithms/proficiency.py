"""Evidence-weighted proficiency scoring (0–100).

Tune these constants from evaluation data; callers never embed source weights.
"""
EVIDENCE_WEIGHTS = {
    "documents": 15.0,   # a resume claim requires later corroboration
    "courses": 40.0,
    "projects": 35.0,
    "certifications": 50.0,
    "internships": 60.0,
    # Teacher-authored assessment of one skill: externally validated *knowledge*,
    # weighted at the certification tier. strength = percentage/100, so a scored
    # attempt contributes (50 × score) — an 80% test adds 40, never 80: a single
    # test is evidence of demonstrated performance, not proof of mastery.
    "assessments": 50.0,
}
DEFAULT_EVIDENCE_WEIGHT = 10.0

def score(evidence_rows) -> float:
    strongest_document = None
    other_total = 0.0

    for row in evidence_rows:
        weight = EVIDENCE_WEIGHTS.get(row.source_table, DEFAULT_EVIDENCE_WEIGHT)
        contribution = weight * float(row.strength)

        if row.source_table == "documents":
            if strongest_document is None or contribution > strongest_document:
                strongest_document = contribution
        else:
            other_total += contribution

    document_total = 0.0 if strongest_document is None else strongest_document
    return round(min(document_total + other_total, 100.0), 2)
