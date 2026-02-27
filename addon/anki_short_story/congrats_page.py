"""Congrats page — opens story dialog when a review session ends.

When the user finishes reviewing, this module checks for problematic cards
and opens a StoryWebDialog popup (the same dialog used from the reviewer
More menu).  A boolean setting ``show_story_on_congrats`` controls whether
the dialog appears automatically.

Also adds a "Generate Short Story" button to the overview bottom bar
(both the deck overview and the congrats screen) via the
``overview_will_render_bottom`` filter hook.
"""

from __future__ import annotations

import logging
from typing import Callable

from .db_helpers import get_current_deck_id, is_review_session_finished

logger = logging.getLogger(__name__)

_shown_this_session = False


def on_overview_did_refresh(overview) -> None:
    """Hook callback: show story dialog when review session ends."""
    global _shown_this_session

    if not overview.mw.col:
        return

    is_finished = is_review_session_finished(overview.mw.col)
    logger.debug("on_overview_did_refresh: is_finished=%s", is_finished)
    if is_finished:
        if not _shown_this_session:
            _shown_this_session = True

            from aqt import mw

            config = mw.addonManager.getConfig(
                mw.addonManager.addonFromModule(__name__)
            ) or {}

            if not config.get("show_story_on_congrats", True):
                logger.debug("on_overview_did_refresh: show_story_on_congrats disabled")
                return

            deck_id = get_current_deck_id(overview.mw.col)

            from .story_dialog import StoryWebDialog

            StoryWebDialog.open_if_cards(mw, deck_id)
    else:
        _shown_this_session = False


def on_overview_will_render_bottom(
    link_handler: Callable[[str], bool],
    links: list[list[str]],
) -> Callable[[str], bool]:
    """Add 'Generate Short Story' button to the overview bottom bar."""
    from aqt import mw

    links.append(["", "generate_story", "Generate Short Story"])

    def wrapped_link_handler(url: str) -> bool:
        if url == "generate_story":
            from .story_dialog import StoryWebDialog

            deck_id = get_current_deck_id(mw.col)
            if not StoryWebDialog.open_if_cards(mw, deck_id):
                from aqt.utils import showInfo

                showInfo("No problematic cards found for this deck.")
            return False
        return link_handler(url)

    return wrapped_link_handler
