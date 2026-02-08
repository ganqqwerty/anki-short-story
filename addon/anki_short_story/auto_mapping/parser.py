"""LLM response parsing and validation for auto-mapping."""

from __future__ import annotations

import json

from .types import FieldMapping


def extract_json(text: str) -> str:
    """Strip markdown code fences if present."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove opening fence (```json or ```) and closing fence (```)
        if lines[-1].strip() == "```":
            lines = lines[1:-1]
        else:
            lines = lines[1:]
        text = "\n".join(lines).strip()
    return text


def parse_llm_response(
    response: str,
    valid_field_names: list[str],
) -> tuple[FieldMapping | None, bool, str | None]:
    """Parse and validate LLM response JSON.

    Returns:
        (mapping, not_language, error):
        - Success:       (FieldMapping, False, None)
        - Not language:  (None, True, None)
        - Parse error:   (None, False, error_string)
    """
    cleaned = extract_json(response)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as e:
        return None, False, f"Invalid JSON: {e}"

    if not isinstance(data, dict):
        return None, False, "Response is not a JSON object"

    # Check for not-language indicator
    if data.get("not_language") is True:
        return None, True, None

    # Validate required keys
    required = ("target_word", "definition", "target_sentence")
    missing = [k for k in required if k not in data]
    if missing:
        return None, False, f"Missing keys: {missing}"

    tw = data["target_word"]
    df = data["definition"]
    ts = data["target_sentence"]

    # Validate all values are strings
    if not all(isinstance(v, str) for v in (tw, df, ts)):
        return None, False, "Field values must be strings"

    # Validate field names exist in the note type
    valid_set = set(valid_field_names)
    for role, value in [("target_word", tw), ("definition", df), ("target_sentence", ts)]:
        if value not in valid_set:
            return None, False, (
                f'{role} maps to "{value}" which is not a valid field name. '
                f"Valid fields: {valid_field_names}"
            )

    # Validate all three are distinct
    if len({tw, df, ts}) < 3:
        return None, False, "Each role must map to a different field"

    return FieldMapping(target_word=tw, definition=df, target_sentence=ts), False, None
