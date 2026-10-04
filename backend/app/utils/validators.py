from pathlib import Path

from app.config import settings
from app.core.exceptions import APIError

ALLOWED_EXTENSIONS = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def validate_upload(filename: str | None, content: bytes) -> str:
    if not filename:
        raise APIError(400, "A filename is required", "MISSING_FILENAME")
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise APIError(415, "Only PDF and DOCX files are supported", "UNSUPPORTED_FILE_TYPE")
    if not content:
        raise APIError(400, "Empty files cannot be processed", "EMPTY_FILE")
    if len(content) > settings.max_upload_bytes:
        raise APIError(413, f"File exceeds the {settings.max_upload_bytes} byte limit", "FILE_TOO_LARGE")
    return extension
