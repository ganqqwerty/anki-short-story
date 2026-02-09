"""Reviewer menu integration — adds 'Generate Short Story' to the reviewer's More menu.

This module provides the menu entry for generating stories during card review.
The story dialog itself lives in story_dialog.py.
Bridge command handling is in bridge_handler.py.
"""

import logging

from aqt import gui_hooks, mw
from aqt.qt import qconnect
from aqt.utils import showInfo

logger = logging.getLogger(__name__)


def on_reviewer_context_menu(reviewer, menu) -> None:
    """Add 'Generate Short Story' to the reviewer's More menu.

    This hook is called when the user opens the More menu during review.
    """
    logger.debug("on_reviewer_context_menu: adding menu item")
    action = menu.addAction("Generate Short Story")
    qconnect(action.triggered, lambda: _generate_from_reviewer(reviewer))


def _generate_from_reviewer(reviewer) -> None:
    """Open story dialog for current deck from reviewer."""
    logger.debug("_generate_from_reviewer called")

    card = reviewer.card
    if not card:
        showInfo("No card is being reviewed.")
        return

    from .story_dialog import StoryWebDialog

    if not StoryWebDialog.open_if_cards(mw, card.did):
        showInfo("No problematic cards found for this deck.")


def setup_reviewer_menu() -> None:
    """Register the hook for reviewer context menu."""
    gui_hooks.reviewer_will_show_context_menu.append(on_reviewer_context_menu)
    logger.debug("Reviewer menu hook registered")
