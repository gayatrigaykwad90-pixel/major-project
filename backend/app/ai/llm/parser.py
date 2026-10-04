"""Parse and validate structured JSON returned by an LLM."""
import json
import re
from typing import Any


def parse_json_response(content: str) -> Any:
    text = content.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}|\[.*\]", text, flags=re.S)
        if not match:
            raise ValueError("LLM response did not contain valid JSON") from None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise ValueError("LLM response contained malformed JSON") from exc

def parse_skill_candidates(content: str) -> list[dict[str, Any]]:
    parsed = parse_json_response(content)
    rows = parsed.get("skills", []) if isinstance(parsed, dict) else parsed
    if not isinstance(rows, list):
        raise ValueError("Expected a skills array")
    output=[]
    for row in rows:
        if not isinstance(row, dict) or not row.get("skill_name") or not row.get("matched_text"):
            continue
        try:
            confidence=max(0.0,min(1.0,float(row.get("confidence",0.5))))
        except (TypeError,ValueError):
            confidence=0.5
        output.append({"skill_name":str(row["skill_name"]).strip(),"matched_text":str(row["matched_text"]).strip(),"confidence":confidence})
    return output
