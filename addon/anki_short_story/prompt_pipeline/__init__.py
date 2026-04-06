"""Shared prompt assembly pipeline for story generation modes."""

from .core import (
    DEFAULT_PROMPT_TEMPLATE,
    assemble_preview_prompt,
    assemble_story_prompt,
    build_variable_context,
)
from .template_contract import (
    FORBIDDEN_TEMPLATE_REFERENCES,
    RESERVED_PROMPT_VARIABLE_NAMES,
)
from .xml_cards import (
    DEFAULT_PROMPT_CARD_FIELDS,
    PROMPT_CARD_FIELD_ORDER,
    get_prompt_card_fields,
)

__all__ = [
    "DEFAULT_PROMPT_CARD_FIELDS",
    "DEFAULT_PROMPT_TEMPLATE",
    "FORBIDDEN_TEMPLATE_REFERENCES",
    "PROMPT_CARD_FIELD_ORDER",
    "RESERVED_PROMPT_VARIABLE_NAMES",
    "assemble_preview_prompt",
    "assemble_story_prompt",
    "build_variable_context",
    "get_prompt_card_fields",
]
