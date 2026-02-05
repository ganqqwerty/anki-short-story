"""
Problematic cards summary — shown on the congrats screen after reviews end.

The single entry point is build_html(col).  Everything else is an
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


def build_html(col: Collection) -> str | None:
    """Build the HTML snippet for problematic cards, or None if there are none.

    The caller is responsible for displaying it (e.g. injecting into the
    congrats page).
    """
    results = get_problematic_cards(col)
    if not results:
        return None

    lines: list[str] = []
    for cid, again_count in results:
        try:
            card = col.get_card(cid)
            first_field = _strip_html(card.note().fields[0])
        except Exception:
            continue  # card may have been deleted
        if not first_field:
            first_field = "(empty)"
        lines.append(f"<li><b>Again &times;{again_count}</b> &mdash; {first_field}</li>")

    if not lines:
        return None

    return (
        '<div style="margin-top:24px; text-align:left; display:inline-block;">'
        "<b>Cards you struggled with today:</b>"
        "<ul>" + "".join(lines) + "</ul>"
        "</div>"
    )
