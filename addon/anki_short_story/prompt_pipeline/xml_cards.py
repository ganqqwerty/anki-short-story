"""Backend-owned XML card serialization for prompt assembly.

`card_id` is prompt metadata, not a user-configurable card field. It must be
serialized for every card in every mode so annotated linking can always map
tokens back to the originating Anki card.
"""

from __future__ import annotations

from html import escape
from typing import Any

MANDATORY_XML_FIELDS = ("card_id",)
OPTIONAL_XML_FIELDS = ("word", "definition", "sentence", "again_count")
PROMPT_CARD_FIELD_ORDER = OPTIONAL_XML_FIELDS
DEFAULT_PROMPT_CARD_FIELDS = ("word", "sentence")

_FIELD_LABELS = {
    "card_id": "card_id",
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
    """Return sanitized optional prompt card fields from config."""
    llm_config = config.get("llm", {})
    raw_fields = llm_config.get("prompt_card_fields", DEFAULT_PROMPT_CARD_FIELDS)
    if not isinstance(raw_fields, list):
        raw_fields = list(DEFAULT_PROMPT_CARD_FIELDS)

    seen: set[str] = set()
    fields: list[str] = []
    for field in raw_fields:
        if field in OPTIONAL_XML_FIELDS and field not in seen:
            fields.append(field)
            seen.add(field)

    if fields:
        return fields
    return list(DEFAULT_PROMPT_CARD_FIELDS)


def _validated_card_id(card: dict[str, Any]) -> int:
    """Return the authoritative card id or raise when the invariant is broken."""
    card_id = card.get("card_id")
    if isinstance(card_id, bool) or not isinstance(card_id, int):
        raise ValueError(f"Prompt card is missing a valid integer card_id: {card!r}")
    return card_id


def _xml_fields_for_prompt(optional_fields: list[str]) -> list[str]:
    """Return mandatory prompt metadata plus sanitized optional card fields."""
    seen: set[str] = set()
    fields = list(MANDATORY_XML_FIELDS)
    for field in optional_fields:
        if field in OPTIONAL_XML_FIELDS and field not in seen:
            fields.append(field)
            seen.add(field)
    return fields


def build_cards_xml(card_data: list[dict[str, Any]], optional_fields: list[str]) -> str:
    """Serialize card data into XML with mandatory card metadata first."""
    fields = _xml_fields_for_prompt(optional_fields)
    lines = ["<cards>"]
    for card in card_data:
        card_id = _validated_card_id(card)
        lines.append("  <card>")
        for field in fields:
            label = _FIELD_LABELS[field]
            value = card_id if field == "card_id" else card.get(field, "")
            value = escape(str(value), quote=False)
            lines.append(f"    <{label}>{value}</{label}>")
        lines.append("  </card>")
    lines.append("</cards>")
    return "\n".join(lines)


def get_sample_cards() -> list[dict[str, Any]]:
    """Return sample cards for prompt preview."""
    return [dict(card) for card in _SAMPLE_CARDS]
