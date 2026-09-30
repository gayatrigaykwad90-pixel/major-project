import re


def clean_text(text: str) -> str:
    """Normalize extractor output and discard repeated, low-signal page noise."""
    text = text.replace("\x00", " ").replace("\r", "\n")
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.split("\n")]
    lines = [line for line in lines if line and not re.fullmatch(r"(page\s*)?\d+(\s*(of|/)\s*\d+)?", line, re.I)]
    return "\n".join(lines)
