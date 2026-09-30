from dataclasses import dataclass
import re
from typing import Iterable


@dataclass(frozen=True)
class ExtractedPhrase:
    text: str
    start: int
    end: int


def extract_candidates(text: str, skills: Iterable) -> list[ExtractedPhrase]:
    """Find canonical names and aliases, preserving the actual resume wording."""
    found: list[ExtractedPhrase] = []
    for skill in skills:
        for term in [skill.name, *(skill.aliases or [])]:
            term = term.strip()
            if not term:
                continue
            pattern = r"(?<!\w)" + re.escape(term) + r"(?!\w)"
            found.extend(ExtractedPhrase(match.group(0), match.start(), match.end())
                         for match in re.finditer(pattern, text, flags=re.IGNORECASE))
    return sorted(found, key=lambda hit: (hit.start, hit.end))


def phrase_windows(text: str) -> list[str]:
    """Lightweight phrases for optional semantic normalization of resume bullets."""
    return [part.strip() for part in re.split(r"[,;\n•|]", text) if 1 < len(part.strip()) <= 80]
