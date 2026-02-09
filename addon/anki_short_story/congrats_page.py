"""Congrats page — opens story dialog when a review session ends.

When the user finishes reviewing, this module checks for problematic cards
and opens a StoryWebDialog popup (the same dialog used from the reviewer
More menu).  A boolean setting ``show_story_on_congrats`` controls whether
the dialog appears automatically.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

_shown_this_session = False


def on_overview_did_refresh(overview) -> None:
    """Hook callback: show story dialog when review session ends."""
    global _shown_this_session

    is_finished = overview.mw.col.sched._is_finished()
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

            deck_id = overview.mw.col.decks.get_current_id()

            from .story_dialog import StoryWebDialog

            StoryWebDialog.open_if_cards(mw, deck_id)
    else:
        _shown_this_session = False
