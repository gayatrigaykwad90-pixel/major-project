from datetime import datetime

from pydantic import BaseModel


class DocumentJobResponse(BaseModel):
    id: int
    status: str
    extracted_text: str | None = None
    error_message: str | None = None
    model_config = {"from_attributes": True}

class DocumentResponse(BaseModel):
    id: int
    filename: str
    content_type: str | None = None
    created_at: datetime
    job: DocumentJobResponse | None = None
    model_config = {"from_attributes": True}
