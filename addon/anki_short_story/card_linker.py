"""Backend-authoritative card-link resolution for annotated stories.

Pure-layer module — no aqt/anki imports.

Resolves token card_ids by:
1. Validating model-provided card_ids against visible cards.
2. Recovering links via case-insensitive lemma matching.
3. Breaking ties by visible card order (first match wins).
"""

from __future__ import annotations

import copy
import logging
from typing import Any

logger = logging.getLogger(__name__)


def resolve_card_links(
    story_data: dict[str, Any],
    visible_cards: list[dict[str, Any]],
) -> dict[str, Any]:
    """Resolve card_ids on all tokens in story_data.

    For each non-PUNCT token:
    - If it has a valid card_id matching a visible card, keep it.
    - Otherwise, attempt lemma-based recovery against visible cards (in order).
    - First match wins (visible-order tie-breaking).

    Returns a deep copy with resolved card_ids.
    """
    result = copy.deepcopy(story_data)
    valid_ids = {c["card_id"] for c in visible_cards}

    for para in result["paragraphs"]:
        for sent in para["sentences"]:
            for tok in sent["tokens"]:
                _resolve_token(tok, visible_cards, valid_ids)
    return result


def _resolve_token(
    tok: dict[str, Any],
    visible_cards: list[dict[str, Any]],
    valid_ids: set[int],
) -> None:
    """Resolve card_id for a single token (mutates in place)."""
    # PUNCT tokens never get card links
    if tok.get("pos") == "PUNCT":
        tok.pop("card_id", None)
        return

    card_id = tok.get("card_id")

    # Step 1: Validate preserved card_id
    if isinstance(card_id, int) and card_id > 0 and card_id in valid_ids:
        return  # Valid — keep it

    # Clear invalid card_id
    tok.pop("card_id", None)

    # Step 2: Lemma-based recovery
    lemma = tok.get("lemma", "")
    if not lemma:
        return

    lemma_lower = lemma.lower()
    for card in visible_cards:
        if card["word"].lower() == lemma_lower:
            tok["card_id"] = card["card_id"]
            return

    # Also try matching against the surface word
    word_lower = tok.get("word", "").lower()
    for card in visible_cards:
        if card["word"].lower() == word_lower:
            tok["card_id"] = card["card_id"]
            return


def build_card_map(
    visible_cards: list[dict[str, Any]],
) -> dict[int, dict[str, str]]:
    """Build card_id → {word, definition, sentence} map for tooltip rendering."""
    return {
        c["card_id"]: {
            "word": c.get("word", ""),
            "definition": c.get("definition", ""),
            "sentence": c.get("sentence", ""),
        }
        for c in visible_cards
    }
