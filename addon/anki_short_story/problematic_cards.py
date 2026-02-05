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


def get_problematic_cards(col: Collection) -> list[tuple[int, int]]:
    """Return today's most-problematic cards as [(card_id, again_count), ...].

    Currently defined as: cards answered Again (ease=1) today, ranked by
    how many times Again was pressed.  Edit this function to refine the
    definition (e.g. weight by interval, include Hard, factor in time spent).
    """
    today_start_ms = (col.sched.day_cutoff - 86400) * 1000
    return col.db.all(
        """
        SELECT cid, count(*) as again_count
        FROM revlog
        WHERE id > ?
          AND ease = 1
          AND type != 4
        GROUP BY cid
        ORDER BY again_count DESC
        LIMIT 10
        """,
        today_start_ms,
    )


def _strip_html(text: str) -> str:
    """Strip HTML tags and collapse whitespace."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()


def build_html(col: Collection, config: dict | None) -> str | None:
    """Build the HTML snippet for problematic cards, or None if there are none.

    config is the raw dict returned by addonManager.getConfig().  Cards whose
    Note Type has no complete mapping in config["mappings"] are skipped.

    The caller is responsible for displaying the result (e.g. injecting into
    the congrats page).
    """
    mappings: dict[str, dict[str, str]] = (config or {}).get("mappings", {})

    results = get_problematic_cards(col)
    if not results:
        return None

    lines: list[str] = []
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

        lines.append(
            f"<li><b>Again &times;{again_count}</b> &mdash; "
            f"<b>Word:</b> {word} &middot; "
            f"<b>Def:</b> {defn} &middot; "
            f"<b>Sentence:</b> {sentence}</li>"
        )

    if not lines:
        return None

    return (
        '<div style="margin-top:24px; text-align:left; display:inline-block;">'
        "<b>Cards you struggled with today:</b>"
        "<ul>" + "".join(lines) + "</ul>"
        "</div>"
    )
