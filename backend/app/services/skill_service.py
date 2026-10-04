"""Skill evidence writes and derived student-skill cache maintenance."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.confidence import score as confidence_score
from app.algorithms.confidence import status as evidence_status
from app.algorithms.freshness import score as freshness_score
from app.algorithms.proficiency import score as proficiency_score
from app.graph.graph_builder import sync_student_skills
from app.models.student_skill import SkillEvidence, StudentSkill


def rebuild_student_skills(db: Session, student_id: int) -> None:
    """Recalculate cache rows from evidence rather than accepting direct edits."""
    evidence = db.scalars(select(SkillEvidence).where(SkillEvidence.student_id == student_id)).all()
    current = {row.skill_id: row for row in db.scalars(
        select(StudentSkill).where(StudentSkill.student_id == student_id)
    )}
    grouped: dict[int, list[SkillEvidence]] = {}
    for row in evidence:
        grouped.setdefault(row.skill_id, []).append(row)
    evidence_ids = set(grouped)
    for row in current.values():
        if row.skill_id not in evidence_ids:
            db.delete(row)
    for skill_id, rows in grouped.items():
        cache = current.get(skill_id)
        if cache is None:
            db.add(StudentSkill(student_id=student_id, skill_id=skill_id,
                                proficiency=proficiency_score(rows), confidence=confidence_score(rows),
                                freshness=freshness_score(max((row.created_at for row in rows if row.created_at), default=None)), status=evidence_status(rows)))
        else:
            cache.proficiency, cache.confidence = proficiency_score(rows), confidence_score(rows)
            cache.freshness, cache.status = freshness_score(max((row.created_at for row in rows if row.created_at), default=None)), evidence_status(rows)


def record_evidence(db: Session, student_id: int, skill_id: int, source_table: str, source_id: int, strength: float = 1.0) -> SkillEvidence:
    """Idempotently add an evidence record, then refresh the derived cache."""
    evidence = db.scalar(select(SkillEvidence).where(
        SkillEvidence.student_id == student_id, SkillEvidence.skill_id == skill_id,
        SkillEvidence.source_table == source_table, SkillEvidence.source_id == source_id,
    ))
    if evidence is None:
        evidence = SkillEvidence(student_id=student_id, skill_id=skill_id,
                                 source_table=source_table, source_id=source_id, strength=strength)
        db.add(evidence)
        db.flush()
    rebuild_student_skills(db, student_id)
    db.commit()
    sync_student_skills(db, student_id)
    db.refresh(evidence)
    return evidence
