from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.ai.skill_extraction.matcher import match_text
from app.core.exceptions import not_found
from app.database import get_db
from app.dependencies import require_role
from app.models.document import Document, DocumentProcessingJob
from app.models.student import StudentProfile
from app.models.skill import Skill
from app.models.student_skill import SkillEvidence, StudentSkill
from app.models.user import User
from app.schemas.skill import (SkillExtractionCandidate, SkillExtractionCommitRequest,
                               SkillExtractionRequest, StudentSkillDetail,
                               StudentSkillResponse)
from app.services.skill_service import record_evidence
router = APIRouter(prefix="/skills", tags=["skills"])
def _profile(db: Session, user_id: int):
    return db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))

@router.get("", response_model=list[StudentSkillResponse])
def list_skills(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    profile = _profile(db, user.id)
    if profile is None:
        return []
    rows = db.execute(select(StudentSkill, Skill.name).join(Skill, Skill.id == StudentSkill.skill_id)
                      .where(StudentSkill.student_id == profile.id).order_by(Skill.name)).all()
    return [{"skill_id": cached.skill_id, "skill_name": name, "proficiency": cached.proficiency,
             "confidence": cached.confidence, "status": cached.status} for cached, name in rows]
@router.post("/extract", response_model=list[SkillExtractionCandidate])
def extract_skills(payload: SkillExtractionRequest, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    if payload.raw_text:
        text = payload.raw_text
    else:
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
        document = db.scalar(select(Document).where(Document.id == payload.document_id, Document.student_id == profile.id)) if profile else None
        if document is None:
            raise not_found("Document")
        job = db.scalar(select(DocumentProcessingJob).where(DocumentProcessingJob.document_id == document.id).order_by(DocumentProcessingJob.id.desc()))
        if job is None or job.status != "completed" or not job.extracted_text:
            raise not_found("Processed document")
        text = job.extracted_text
    skills = db.scalars(select(Skill).order_by(Skill.name)).all()
    results = match_text(text, skills)
    names = {skill.id: skill.name for skill in skills}
    return [{**result.__dict__, "skill_name": names[result.skill_id]} for result in results]

@router.post("/commit", response_model=list[StudentSkillResponse])
def commit_extraction(payload: SkillExtractionCommitRequest, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    profile = _profile(db, user.id)
    document = db.scalar(select(Document).where(Document.id == payload.document_id, Document.student_id == profile.id)) if profile else None
    if document is None:
        raise not_found("Document")
    for candidate in payload.candidates:
        if db.get(Skill, candidate.skill_id) is None:
            raise not_found("Skill")
        record_evidence(db, profile.id, candidate.skill_id, "documents", document.id, candidate.confidence)
    return list_skills(db, user)

@router.get("/{skill_id}", response_model=StudentSkillDetail)
def get_skill(skill_id: int, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    profile = _profile(db, user.id)
    cached = db.scalar(select(StudentSkill).where(StudentSkill.student_id == profile.id, StudentSkill.skill_id == skill_id)) if profile else None
    skill = db.get(Skill, skill_id)
    if cached is None or skill is None:
        raise not_found("Skill")
    evidence = db.scalars(select(SkillEvidence).where(
        SkillEvidence.student_id == profile.id, SkillEvidence.skill_id == skill_id).order_by(SkillEvidence.id)).all()
    return {"skill_id": skill_id, "skill_name": skill.name, "proficiency": cached.proficiency,
            "confidence": cached.confidence, "status": cached.status, "evidence": evidence}
