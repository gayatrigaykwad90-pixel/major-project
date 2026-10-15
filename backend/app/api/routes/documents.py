from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import not_found, rate_limited
from app.core.rate_limit import upload_rate_limiter
from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.document import DocumentResponse
from app.services.document_service import (
    delete_document,
    get_document_for_user,
    list_documents,
    save_and_process_upload,
)

router = APIRouter(prefix="/documents", tags=["documents"])
@router.get("", response_model=list[DocumentResponse])
def get_documents(db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    return list_documents(db, user.id)

@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    rate_key = f"upload:{user.id}"
    retry_after = upload_rate_limiter.retry_after(rate_key)
    if retry_after is not None:
        raise rate_limited(retry_after, "Too many uploads. Please wait before trying again.")
    upload_rate_limiter.record_attempt(rate_key)
    document, job = save_and_process_upload(db, user.id, file.filename, file.content_type, await file.read(settings.max_upload_bytes + 1))
    return {"id": document.id, "filename": document.filename, "content_type": document.content_type,
            "created_at": document.created_at, "job": job}

@router.delete("/{document_id}", status_code=204)
def remove_document(document_id: int, db: Session = Depends(get_db), user: User = Depends(require_role("student"))):
    """Delete the caller's own document: staff roles get 403, other students 404."""
    document = get_document_for_user(db, user.id, document_id)
    if document is None:
        raise not_found("Document")
    delete_document(db, document)
