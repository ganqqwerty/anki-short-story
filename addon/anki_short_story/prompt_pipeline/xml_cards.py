"""Backend-owned XML card serialization for prompt assembly."""

from __future__ import annotations

from html import escape
from typing import Any

PROMPT_CARD_FIELD_ORDER = ("word", "definition", "sentence", "again_count")
DEFAULT_PROMPT_CARD_FIELDS = ("word", "sentence")

_FIELD_LABELS = {
    "word": "word",
    "definition": "definition",
    "sentence": "sentence",
    "again_count": "again_count",
}

_SAMPLE_CARDS: list[dict[str, Any]] = [
    {
        "card_id": 101,
        "word": "Haus",
        "definition": "house",
        "sentence": "Das ist ein Haus.",
        "again_count": "2",
    },
    {
        "card_id": 102,
        "word": "Baum",
        "definition": "tree",
        "sentence": "Der Baum ist alt.",
        "again_count": "5",
    },
]


def get_prompt_card_fields(config: dict[str, Any]) -> list[str]:
    """Return sanitized prompt card fields from config."""
    llm_config = config.get("llm", {})
    raw_fields = llm_config.get("prompt_card_fields", DEFAULT_PROMPT_CARD_FIELDS)
    if not isinstance(raw_fields, list):
        raw_fields = list(DEFAULT_PROMPT_CARD_FIELDS)

    seen: set[str] = set()
    fields: list[str] = []
    for field in raw_fields:
        if field in _FIELD_LABELS and field not in seen:
            fields.append(field)
            seen.add(field)

    if fields:
        return fields
    return list(DEFAULT_PROMPT_CARD_FIELDS)


def build_cards_xml(card_data: list[dict[str, Any]], fields: list[str]) -> str:
    """Serialize card data into a backend-owned XML block."""
    lines = ["<cards>"]
    for card in card_data:
        lines.append("  <card>")
        for field in fields:
            label = _FIELD_LABELS[field]
            value = escape(str(card.get(field, "")), quote=False)
            lines.append(f"    <{label}>{value}</{label}>")
        lines.append("  </card>")
    lines.append("</cards>")
    return "\n".join(lines)


def get_sample_cards() -> list[dict[str, Any]]:
    """Return sample cards for prompt preview."""
    return [dict(card) for card in _SAMPLE_CARDS]
