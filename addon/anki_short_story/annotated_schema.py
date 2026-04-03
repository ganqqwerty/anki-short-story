"""Strict JSON schema constant and validation for annotated story responses.

Pure-layer module — no aqt/anki imports. Uses stdlib only.
The schema enforces additionalProperties: false at every object level.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

VALID_POS_TAGS = frozenset({
    "NOUN", "VERB", "ADJ", "ADV", "DET", "PRON", "ADP", "AUX",
    "CCONJ", "SCONJ", "PART", "INTJ", "NUM", "PUNCT", "SYM", "X",
})

_TOKEN_PROPERTY_ORDER = (
    "word",
    "translation",
    "pos",
    "lemma",
    "ipa",
    "group",
    "card_id",
    "space_after",
)
_TOKEN_REQUIRED = {"word", "pos"}
_TOKEN_OPTIONAL = {"translation", "lemma", "ipa", "group", "card_id", "space_after"}
_TOKEN_ALL = _TOKEN_REQUIRED | _TOKEN_OPTIONAL
_TOKEN_PROVIDER_REQUIRED = list(_TOKEN_PROPERTY_ORDER)

_SENTENCE_REQUIRED = {"original", "translation", "tokens", "groups"}
_SENTENCE_ALL = _SENTENCE_REQUIRED

_GROUP_REQUIRED = {"id", "phrase", "translation"}
_GROUP_ALL = _GROUP_REQUIRED

_PARAGRAPH_REQUIRED = {"sentences"}
_PARAGRAPH_ALL = _PARAGRAPH_REQUIRED

_ROOT_REQUIRED = {"paragraphs"}
_ROOT_ALL = _ROOT_REQUIRED

_NULLABLE_STRING_SCHEMA = {"type": ["string", "null"]}
_NULLABLE_INTEGER_SCHEMA = {"type": ["integer", "null"]}
_NULLABLE_BOOLEAN_SCHEMA = {"type": ["boolean", "null"]}

# Full JSON Schema dict for provider-side enforcement
ANNOTATED_STORY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "paragraphs": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "sentences": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "original": {"type": "string"},
                                "translation": {"type": "string"},
                                "tokens": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "word": {"type": "string"},
                                            "translation": _NULLABLE_STRING_SCHEMA,
                                            "pos": {
                                                "type": "string",
                                                "enum": sorted(VALID_POS_TAGS),
                                            },
                                            "lemma": _NULLABLE_STRING_SCHEMA,
                                            "ipa": _NULLABLE_STRING_SCHEMA,
                                            "group": _NULLABLE_INTEGER_SCHEMA,
                                            "card_id": _NULLABLE_INTEGER_SCHEMA,
                                            "space_after": _NULLABLE_BOOLEAN_SCHEMA,
                                        },
                                        "required": _TOKEN_PROVIDER_REQUIRED,
                                        "additionalProperties": False,
                                    },
                                },
                                "groups": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "id": {"type": "integer"},
                                            "phrase": {"type": "string"},
                                            "translation": {"type": "string"},
                                        },
                                        "required": ["id", "phrase", "translation"],
                                        "additionalProperties": False,
                                    },
                                },
                            },
                            "required": ["original", "translation", "tokens", "groups"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["sentences"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["paragraphs"],
    "additionalProperties": False,
}


def validate_annotated_response(data: Any) -> None:
    """Validate an annotated story response against the strict schema.

    Raises ValueError with a descriptive message on any validation failure.
    """
    if not isinstance(data, dict):
        raise ValueError(f"Root must be a dict, got {type(data).__name__}")
    _check_additional_properties(data, _ROOT_ALL, "root")
    _check_required(data, _ROOT_REQUIRED, "root")

    paragraphs = data["paragraphs"]
    if not isinstance(paragraphs, list):
        raise ValueError("'paragraphs' must be an array")

    for pi, para in enumerate(paragraphs):
        _validate_paragraph(para, pi)


def _validate_paragraph(para: Any, pi: int) -> None:
    ctx = f"paragraphs[{pi}]"
    if not isinstance(para, dict):
        raise ValueError(f"{ctx} must be a dict")
    _check_additional_properties(para, _PARAGRAPH_ALL, ctx)
    _check_required(para, _PARAGRAPH_REQUIRED, ctx)

    sentences = para["sentences"]
    if not isinstance(sentences, list):
        raise ValueError(f"{ctx}.sentences must be an array")

    for si, sent in enumerate(sentences):
        _validate_sentence(sent, f"{ctx}.sentences[{si}]")


def _validate_sentence(sent: Any, ctx: str) -> None:
    if not isinstance(sent, dict):
        raise ValueError(f"{ctx} must be a dict")
    _check_additional_properties(sent, _SENTENCE_ALL, ctx)
    _check_required(sent, _SENTENCE_REQUIRED, ctx)

    if not isinstance(sent["original"], str):
        raise ValueError(f"{ctx}.original must be a string")
    if not isinstance(sent["translation"], str):
        raise ValueError(f"{ctx}.translation must be a string")

    tokens = sent["tokens"]
    if not isinstance(tokens, list):
        raise ValueError(f"{ctx}.tokens must be an array")
    for ti, tok in enumerate(tokens):
        _validate_token(tok, f"{ctx}.tokens[{ti}]")

    groups = sent["groups"]
    if not isinstance(groups, list):
        raise ValueError(f"{ctx}.groups must be an array")
    for gi, grp in enumerate(groups):
        _validate_group(grp, f"{ctx}.groups[{gi}]")


def _validate_token(tok: Any, ctx: str) -> None:
    if not isinstance(tok, dict):
        raise ValueError(f"{ctx} must be a dict")
    _check_additional_properties(tok, _TOKEN_ALL, ctx)
    _check_required(tok, _TOKEN_REQUIRED, ctx)

    if not isinstance(tok["word"], str):
        raise ValueError(f"{ctx}.word must be a string")
    pos = tok["pos"]
    if not isinstance(pos, str) or pos not in VALID_POS_TAGS:
        raise ValueError(f"{ctx}.pos must be one of {sorted(VALID_POS_TAGS)}, got {pos!r}")

    # Optional field type checks. The provider-facing schema requires these
    # keys and allows null, but we also accept omission for backward
    # compatibility with older fixtures and local test payloads.
    for field in ("translation", "lemma", "ipa"):
        if field in tok and tok[field] is not None and not isinstance(tok[field], str):
            raise ValueError(f"{ctx}.{field} must be a string")
    if "group" in tok and tok["group"] is not None and not _is_int(tok["group"]):
        raise ValueError(f"{ctx}.group must be an integer")
    if "card_id" in tok and tok["card_id"] is not None and not _is_int(tok["card_id"]):
        raise ValueError(f"{ctx}.card_id must be an integer")
    if "space_after" in tok and tok["space_after"] is not None and not isinstance(tok["space_after"], bool):
        raise ValueError(f"{ctx}.space_after must be a boolean")


def _validate_group(grp: Any, ctx: str) -> None:
    if not isinstance(grp, dict):
        raise ValueError(f"{ctx} must be a dict")
    _check_additional_properties(grp, _GROUP_ALL, ctx)
    _check_required(grp, _GROUP_REQUIRED, ctx)

    if not isinstance(grp["id"], int):
        raise ValueError(f"{ctx}.id must be an integer")
    if not isinstance(grp["phrase"], str):
        raise ValueError(f"{ctx}.phrase must be a string")
    if not isinstance(grp["translation"], str):
        raise ValueError(f"{ctx}.translation must be a string")


def _check_required(obj: dict, required: set[str], ctx: str) -> None:
    missing = required - obj.keys()
    if missing:
        raise ValueError(f"{ctx} missing required fields: {sorted(missing)}")


def _check_additional_properties(obj: dict, allowed: set[str], ctx: str) -> None:
    extra = obj.keys() - allowed
    if extra:
        raise ValueError(f"{ctx} has unexpected properties: {sorted(extra)}")


def _is_int(value: Any) -> bool:
    """Return True for int values while rejecting bools."""
    return isinstance(value, int) and not isinstance(value, bool)
