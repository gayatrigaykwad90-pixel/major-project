from pathlib import Path


class FileParseError(ValueError):
    pass


def extract_text(path: str | Path) -> str:
    path = Path(path)
    try:
        if path.suffix.lower() == ".pdf":
            import fitz
            with fitz.open(path) as document:
                return "\n".join(page.get_text("text") for page in document)
        if path.suffix.lower() == ".docx":
            from docx import Document
            return "\n".join(paragraph.text for paragraph in Document(path).paragraphs)
    except Exception as exc:
        raise FileParseError(f"Unable to read {path.suffix.upper().lstrip('.')}: {exc}") from exc
    raise FileParseError("Unsupported file type")
