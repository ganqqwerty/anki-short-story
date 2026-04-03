"""Text reconstruction and sentence marking for annotated story responses.

Pure-layer module — no aqt/anki imports. Uses stdlib only.
"""

from __future__ import annotations

import copy
import logging
import re
import unicodedata
from typing import Any

logger = logging.getLogger(__name__)
_WHITESPACE_RE = re.compile(r"\s+")


def reconstruct_sentence_text(tokens: list[dict[str, Any]]) -> str:
    """Reconstruct visible sentence text from tokens respecting space_after.

    Joins token ``word`` fields, inserting a space after each token unless
    ``space_after`` is explicitly ``False``. No trailing space on the last token.
    """
    parts: list[str] = []
    for i, tok in enumerate(tokens):
        parts.append(tok["word"])
        if i < len(tokens) - 1 and tok.get("space_after", True) is not False:
            parts.append(" ")
    return "".join(parts)


def reconstruct_story_text(data: dict[str, Any]) -> str:
    """Reconstruct full story plain text from annotated data.

    Sentences are joined by a single space within each paragraph.
    Paragraphs are separated by double newlines.
    """
    paragraphs: list[str] = []
    for para in data["paragraphs"]:
        sentences: list[str] = []
        for sent in para["sentences"]:
            if sent.get("_reconstruction_ok") is False and isinstance(sent.get("original"), str):
                sentences.append(sent["original"])
            else:
                sentences.append(reconstruct_sentence_text(sent["tokens"]))
        paragraphs.append(" ".join(sentences))
    return "\n\n".join(paragraphs)


def validate_sentence_reconstruction(sentence: dict[str, Any]) -> bool:
    """Check if token reconstruction matches the sentence's original field.

    Returns True if the reconstructed text (stripped) matches ``original`` (stripped).
    """
    reconstructed = reconstruct_sentence_text(sentence["tokens"])
    original = sentence["original"]
    if _normalize_visible_text(reconstructed) == _normalize_visible_text(original):
        return True

    logger.info(
        "Annotated mode: sentence degraded due to token reconstruction mismatch | original=%r | reconstructed=%r",
        original,
        reconstructed,
    )
    return False


def mark_sentences(data: dict[str, Any]) -> dict[str, Any]:
    """Deep-copy story data and add ``_interactive`` flag to each sentence.

    ``_interactive`` means the sentence still has token-level rendering data.
    ``_reconstruction_ok`` tracks whether tokens reproduce ``original`` exactly.
    """
    result = copy.deepcopy(data)
    for para in result["paragraphs"]:
        for sent in para["sentences"]:
            has_tokens = bool(sent.get("tokens"))
            reconstruction_ok = has_tokens and validate_sentence_reconstruction(sent)
            sent["_interactive"] = has_tokens
            sent["_reconstruction_ok"] = reconstruction_ok
    return result


def _normalize_visible_text(text: str) -> str:
    """Normalize visible text for tolerant reconstruction comparison."""
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.replace("\u00A0", " ")
    normalized = _WHITESPACE_RE.sub(" ", normalized).strip()
    return normalized
