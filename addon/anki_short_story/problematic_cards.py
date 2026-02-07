"""
Problematic cards summary — shown on the congrats screen after reviews end.

The single entry point is build_html(col, config).  Everything else is an
implementation detail.

To change what "problematic" means, edit get_problematic_cards() only.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from anki.collection import Collection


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

    return col.db.all(sql, *params)


def _strip_html(text: str) -> str:
    """Strip HTML tags and collapse whitespace."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()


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
        try:
            card = col.get_card(cid)
            note = card.note()
            mid_str = str(note.mid)
        except Exception:
            continue  # card may have been deleted

        # skip cards whose Note Type has no (complete) mapping
        mapping = mappings.get(mid_str)
        if not mapping:
            continue
        tw_field = mapping.get("target_word")
        df_field = mapping.get("definition")
        ts_field = mapping.get("target_sentence")
        if not all([tw_field, df_field, ts_field]):
            continue  # incomplete mapping — treat as unconfigured

        # resolve field names → indices via the current model definition
        note_type = col.models.get(note.mid)
        if note_type is None:
            continue
        name_to_idx = {fld["name"]: fld["ord"] for fld in note_type["flds"]}

        try:
            word     = _strip_html(note.fields[name_to_idx[tw_field]])  or "(empty)"
            defn     = _strip_html(note.fields[name_to_idx[df_field]])  or "(empty)"
            sentence = _strip_html(note.fields[name_to_idx[ts_field]])  or "(empty)"
        except (KeyError, IndexError):
            continue  # field name no longer exists in the note type

        card_data.append({
            "card_id": cid,
            "word": word,
            "definition": defn,
            "sentence": sentence,
            "again_count": str(again_count),
        })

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

    # If we had problematic cards but they were all filtered out, show instruction message
    if not card_data:
        return (
            '<div style="margin-top:24px; text-align:left; display:inline-block;">'
            "<b>Cards you struggled with today:</b>"
            '<p style="margin-top:8px; color:#d32f2f;">You have problematic cards, but their note types are not configured yet.</p>'
            '<p style="margin-top:8px;">To see them and generate stories:</p>'
            '<ol style="margin-top:4px; margin-left:20px;">'
            '<li>Go to <b>Tools → Add-ons → Anki Short Story → Config</b></li>'
            '<li>Find your note type in the list</li>'
            '<li>Map the fields: <b>Word</b>, <b>Definition</b>, and <b>Sentence</b></li>'
            '<li>Click OK and restart your review session</li>'
            '</ol>'
            "</div>"
        )

    # We have displayable cards, show them
    lines: list[str] = []
    for card in card_data:
        lines.append(
            f"<li><b>Again &times;{card['again_count']}</b> &mdash; "
            f"<b>Word:</b> {card['word']} &middot; "
            f"<b>Def:</b> {card['definition']} &middot; "
            f"<b>Sentence:</b> {card['sentence']}</li>"
        )

    return (
        '<div style="margin-top:24px; text-align:left; display:inline-block;">'
        "<b>Cards you struggled with today:</b>"
        "<ul>" + "".join(lines) + "</ul>"
        '<button onclick="pycmd(\'generate_story\'); return false;" '
        'style="margin-top:12px; padding:8px 16px; cursor:pointer;">Generate Story</button>'
        '<div id="story-status" style="margin-top:8px;"></div>'
        '<div id="story-result" style="margin-top:12px; white-space:pre-wrap;"></div>'
        "</div>"
    )
