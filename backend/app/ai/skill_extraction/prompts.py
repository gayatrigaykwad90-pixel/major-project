"""Prompt templates for optional structured skill extraction providers."""
SYSTEM_PROMPT = """Extract only skills explicitly evidenced in the supplied text. Return one JSON object with a skills array. Each item must contain skill_name, matched_text, and confidence (0 to 1). Do not infer personal attributes or invent evidence."""
def extraction_prompt(text: str) -> str:
    return f"Identify explicitly evidenced technical and professional skills in this text. Return JSON only.\n\nTEXT:\n{text[:20000]}"
