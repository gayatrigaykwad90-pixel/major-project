import threading
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import APIError
from app.models.document import Document, DocumentProcessingJob
from app.models.student import StudentProfile
from app.utils.file_parser import FileParseError, extract_text
from app.utils.text_cleaner import clean_text
from app.utils.validators import validate_upload

# One process serializes each quota check with the write it authorizes so two
# concurrent uploads cannot both pass the same cumulative-size check. This
# matches the single-process assumption documented in ``app.core.rate_limit``.
_storage_lock = threading.Lock()


def _student_profile(db: Session, user_id: int) -> StudentProfile:
    return db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))


def process_job(db: Session, job: DocumentProcessingJob, storage_path: Path) -> DocumentProcessingJob:
    """Synchronous MVP worker. A queue can call this same function later."""
    try:
        cleaned = clean_text(extract_text(storage_path))
        if not cleaned:
            raise FileParseError("No extractable text found; this may be a scanned-image document")
        job.status, job.extracted_text, job.error_message = "completed", cleaned, None
    except FileParseError as exc:
        job.status, job.error_message = "failed", str(exc)
    except Exception:
        job.status, job.error_message = "failed", "Unexpected document processing error"
    db.commit()
    db.refresh(job)
    return job


def _stored_bytes(db: Session, profile_id: int) -> int:
    """Cumulative stored size for one owner's documents."""
    return int(db.scalar(
        select(func.coalesce(func.sum(Document.size_bytes), 0)).where(Document.student_id == profile_id)
    ) or 0)


def save_and_process_upload(db: Session, user_id: int, filename: str | None, content_type: str | None, content: bytes) -> tuple[Document, DocumentProcessingJob]:
    extension = validate_upload(filename, content)
    profile = _student_profile(db, user_id)
    if profile is None:
        raise RuntimeError("Student profile is missing")
    directory = Path(settings.upload_dir)
    directory.mkdir(parents=True, exist_ok=True)
    storage_key = f"{uuid4().hex}{extension}"
    destination = directory / storage_key
    with _storage_lock:
        used = _stored_bytes(db, profile.id)
        if used + len(content) > settings.max_storage_bytes_per_owner:
            raise APIError(
                413,
                f"Upload would exceed the {settings.max_storage_bytes_per_owner} byte storage quota "
                f"({used} bytes already stored)",
                "STORAGE_QUOTA_EXCEEDED",
            )
        try:
            destination.write_bytes(content)
        except OSError as exc:
            raise RuntimeError("Unable to save uploaded document") from exc
        try:
            document = Document(student_id=profile.id, filename=filename, storage_key=storage_key,
                                content_type=content_type, size_bytes=len(content))
            db.add(document)
            db.flush()
            job = DocumentProcessingJob(document_id=document.id, status="queued")
            db.add(job)
            db.commit()
            db.refresh(job)
        except Exception:
            db.rollback()
            destination.unlink(missing_ok=True)
            raise
    return document, process_job(db, job, destination)


def get_document_for_user(db: Session, user_id: int, document_id: int) -> Document | None:
    """Owner-scoped lookup: another student's document is simply not found."""
    profile = _student_profile(db, user_id)
    if profile is None:
        return None
    return db.scalar(select(Document).where(Document.id == document_id, Document.student_id == profile.id))


def delete_document(db: Session, document: Document) -> None:
    """Remove an owned document: processing jobs, metadata row, stored file."""
    destination = Path(settings.upload_dir) / document.storage_key
    with _storage_lock:
        db.query(DocumentProcessingJob).filter(DocumentProcessingJob.document_id == document.id).delete(synchronize_session=False)
        db.delete(document)
        db.commit()
        # Best effort after commit: the row is gone, so a leftover file only
        # wastes disk (quota accounting reads rows, never the directory).
        try:
            destination.unlink(missing_ok=True)
        except OSError:
            pass


def list_documents(db: Session, user_id: int) -> list[dict]:
    profile = _student_profile(db, user_id)
    if profile is None:
        return []
    documents = db.scalars(select(Document).where(Document.student_id == profile.id).order_by(Document.created_at.desc())).all()
    result = []
    for document in documents:
        job = db.scalar(select(DocumentProcessingJob).where(DocumentProcessingJob.document_id == document.id).order_by(DocumentProcessingJob.id.desc()))
        result.append({"id": document.id, "filename": document.filename, "content_type": document.content_type,
                       "created_at": document.created_at, "job": job})
    return result
