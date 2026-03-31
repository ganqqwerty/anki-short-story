"""Text reconstruction and sentence marking for annotated story responses.

Pure-layer module — no aqt/anki imports. Uses stdlib only.
"""

from __future__ import annotations

import copy
import logging
from typing import Any

logger = logging.getLogger(__name__)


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
            sentences.append(reconstruct_sentence_text(sent["tokens"]))
        paragraphs.append(" ".join(sentences))
    return "\n\n".join(paragraphs)


def validate_sentence_reconstruction(sentence: dict[str, Any]) -> bool:
    """Check if token reconstruction matches the sentence's original field.

    Returns True if the reconstructed text (stripped) matches ``original`` (stripped).
    """
    reconstructed = reconstruct_sentence_text(sentence["tokens"]).strip()
    original = sentence["original"].strip()
    return reconstructed == original


def mark_sentences(data: dict[str, Any]) -> dict[str, Any]:
    """Deep-copy story data and add ``_interactive`` flag to each sentence.

    Sentences where token reconstruction matches ``original`` get
    ``_interactive: True``. Others get ``_interactive: False`` (degraded).
    """
    result = copy.deepcopy(data)
    for para in result["paragraphs"]:
        for sent in para["sentences"]:
            sent["_interactive"] = validate_sentence_reconstruction(sent)
    return result
