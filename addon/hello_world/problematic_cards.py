"""
Problematic cards summary — shown after the review session ends.

The single entry point is show_problematic_cards(col).  Everything else is
an implementation detail.

To change what "problematic" means, edit get_problematic_cards() only.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from aqt.utils import showInfo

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


def show_problematic_cards(col: Collection) -> None:
    """Fetch today's problematic cards and display their first fields."""
    results = get_problematic_cards(col)
    if not results:
        return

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
        return

    showInfo("<b>Cards you struggled with today:</b><ul>" + "".join(lines) + "</ul>")
