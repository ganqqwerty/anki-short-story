"""
Problematic cards summary — shown on the congrats screen after reviews end.

The single entry point is build_html(col, config).  Everything else is an
implementation detail.

To change what "problematic" means, edit get_problematic_cards() only.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from .templates import render_template, safe_json_for_html

if TYPE_CHECKING:
    from anki.collection import Collection

# Canonical card dict fields produced by _extract_single_card.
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


def get_problematic_cards(
    col: Collection,
    limit: int = 10,
    days_back: int = 0,
    deck_id: int | None = None
) -> list[tuple[int, int]]:
    """Return most-problematic cards as [(card_id, again_count), ...].

    Args:
        col: Anki collection
        limit: Maximum number of cards to return (default: 10)
        days_back: How many days before today to include (0 = today only, 1 = today + yesterday, etc.)
        deck_id: Filter to specific deck (None = all decks)

    Currently defined as: cards answered Again (ease=1), ranked by
    how many times Again was pressed.  Edit this function to refine the
    definition (e.g. weight by interval, include Hard, factor in time spent).
    """
    # Calculate time boundary
    cutoff_seconds = col.sched.day_cutoff - 86400 * (days_back + 1)
    today_start_ms = cutoff_seconds * 1000

    # Build SQL with optional deck filter
    sql = """
        SELECT r.cid, count(*) as again_count
        FROM revlog r
        WHERE r.id > ?
          AND r.ease = 1
          AND r.type != 4
    """
    params: list = [today_start_ms]

    if deck_id is not None:
        sql += " AND r.cid IN (SELECT id FROM cards WHERE did = ?)"
        params.append(deck_id)

    sql += f"""
        GROUP BY r.cid
        ORDER BY again_count DESC
        LIMIT {limit}
    """

    rows: list[tuple[int, int]] = col.db.all(sql, *params)
    return rows


def strip_html(text: str) -> str:
    """Strip HTML tags and collapse whitespace."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()


def _extract_single_card(
    col: Collection,
    cid: int,
    again_count: int,
    mappings: dict[str, dict[str, str]],
) -> dict[str, str | int] | None:
    """Extract data for one card, or None if the card should be skipped."""
    try:
        card = col.get_card(cid)
        note = card.note()
        mid_str = str(note.mid)
    except Exception:
        return None  # card may have been deleted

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
        word     = strip_html(note.fields[name_to_idx[tw_field]])  or "(empty)"
        defn     = strip_html(note.fields[name_to_idx[df_field]])  or "(empty)"
        sentence = strip_html(note.fields[name_to_idx[ts_field]])  or "(empty)"
    except (KeyError, IndexError):
        return None  # field name no longer exists in the note type

    return {
        "card_id": cid,
        "word": word,
        "definition": defn,
        "sentence": sentence,
        "again_count": str(again_count),
    }


def extract_card_data(
    col: Collection,
    config: dict | None,
    limit: int = 10,
    days_back: int = 0,
    deck_id: int | None = None
) -> list[dict[str, str | int]]:
    """Return card data for all problematic cards with valid mappings.

    Args:
        col: Anki collection
        config: Config dict with field mappings
        limit: Maximum number of cards to return (default: 10)
        days_back: How many days before today to include (0 = today only, 1 = today + yesterday, etc.)
        deck_id: Filter to specific deck (None = all decks)

    Returns:
        List of dicts with keys: card_id, word, definition, sentence, again_count.
        Cards whose Note Type is unconfigured or whose model was deleted are skipped.
    """
    mappings: dict[str, dict[str, str]] = (config or {}).get("mappings", {})

    results = get_problematic_cards(col, limit=limit, days_back=days_back, deck_id=deck_id)
    if not results:
        return []

    card_data: list[dict[str, str | int]] = []
    for cid, again_count in results:
        entry = _extract_single_card(col, cid, again_count, mappings)
        if entry is not None:
            card_data.append(entry)

    return card_data


def build_html(
    col: Collection,
    config: dict | None,
    limit: int = 10,
    days_back: int = 0,
    deck_id: int | None = None
) -> str | None:
    """Build the HTML snippet for problematic cards, or None if there are none.

    Args:
        col: Anki collection
        config: Config dict with field mappings
        limit: Maximum number of cards to return (default: 10)
        days_back: How many days before today to include (0 = today only, 1 = today + yesterday, etc.)
        deck_id: Filter to specific deck (None = all decks)

    Returns:
        HTML string or None if there are no problematic cards.
        If problematic cards exist but note types aren't mapped, returns an instruction message.

    Cards whose Note Type has no complete mapping in config["mappings"] are skipped.
    The caller is responsible for displaying the result (e.g. injecting into
    the congrats page).
    """
    # First check if there are any problematic cards at all
    raw_cards = get_problematic_cards(col, limit=limit, days_back=days_back, deck_id=deck_id)
    if not raw_cards:
        return None  # No problematic cards at all

    # Now filter by mappings
    card_data = extract_card_data(col, config, limit=limit, days_back=days_back, deck_id=deck_id)

    # Read tweak buttons from config
    tweaks = (config or {}).get("tweaks", [])
    tweaks_json = safe_json_for_html(tweaks)

    # Prepare context for template
    context = {
        "show_instruction": len(card_data) == 0,
        "cards": card_data,
        "cards_json": safe_json_for_html(card_data),
        "tweaks": tweaks,
        "tweaks_json": tweaks_json,
    }

    return render_template("congrats/problematic_cards.html", **context)
