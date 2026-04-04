"""
Card field extraction utilities.

Pure data module: no HTML rendering, no UI dependencies.
Card *selection* logic (strategies, SQL queries) lives in card_strategies.py.
This module provides field extraction for individual cards and shared constants.
"""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from anki.cards import CardId
    from anki.collection import Collection

logger = logging.getLogger(__name__)

# Field placeholder for empty values
_EMPTY_FIELD = "(empty)"

# Canonical card dict fields produced by extract_single_card.
# Used by prompt_validator for template variable checking and by
# settings_ai_tab for the help text.  Order matters for UI display.
CARD_FIELD_DESCRIPTIONS: dict[str, str] = {
    "word": "target vocabulary word",
    "definition": "word definition",
    "sentence": "example sentence",
    "again_count": "times marked Again",
    "card_id": "unique card ID",
}
CARD_FIELDS: frozenset[str] = frozenset(CARD_FIELD_DESCRIPTIONS)


def strip_html(text: str) -> str:
    """Strip HTML tags and collapse whitespace."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()


def extract_single_card(
    col: Collection,
    cid: int,
    again_count: int | str,
    mappings: dict[str, dict[str, str]],
) -> dict[str, str | int] | None:
    """Extract data for one card, or None if the card should be skipped."""
    try:
        from anki.errors import NotFoundError
    except ModuleNotFoundError:  # pragma: no cover - only for pure unit tests outside Anki
        NotFoundError = LookupError  # type: ignore[misc,assignment]

    try:
        card = col.get_card(cast("CardId", cid))
        note = card.note()
        mid_str = str(note.mid)
    except NotFoundError:
        logger.debug("card %s not found (deleted?)", cid)
        return None
    except Exception as e:
        logger.warning("unexpected error extracting card %s: %s", cid, e)
        return None

    mapping = mappings.get(mid_str)
    if not mapping:
        return None
    tw_field = mapping.get("target_word")
    df_field = mapping.get("definition")
    ts_field = mapping.get("target_sentence")
    if not all([tw_field, df_field, ts_field]):
        return None  # incomplete mapping

    note_type = col.models.get(note.mid)
    if note_type is None:
        return None
    name_to_idx = {fld["name"]: fld["ord"] for fld in note_type["flds"]}

    try:
        word     = strip_html(note.fields[name_to_idx[tw_field]])  or _EMPTY_FIELD
        defn     = strip_html(note.fields[name_to_idx[df_field]])  or _EMPTY_FIELD
        sentence = strip_html(note.fields[name_to_idx[ts_field]])  or _EMPTY_FIELD
    except (KeyError, IndexError):
        return None  # field name no longer exists in the note type

    return {
        "card_id": cid,
        "word": word,
        "definition": defn,
        "sentence": sentence,
        "again_count": str(again_count),
    }


