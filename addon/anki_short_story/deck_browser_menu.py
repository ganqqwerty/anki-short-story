"""Deck browser menu integration — adds 'Generate Short Story' to the deck context menu.

This module provides the menu entry for generating stories from the deck browser.
The story dialog itself lives in story_dialog.py.
"""

import logging

from aqt import gui_hooks, mw
from aqt.qt import QMenu, qconnect
from aqt.utils import showInfo

logger = logging.getLogger(__name__)


def _on_deck_options_menu(menu: QMenu, deck_id: int) -> None:
    """Add 'Generate Short Story' to the deck browser context menu."""
    logger.debug("_on_deck_options_menu: adding menu item for deck %d", deck_id)
    action = menu.addAction("Generate Short Story")
    assert action is not None
    qconnect(action.triggered, lambda: _generate_for_deck(deck_id))


def _generate_for_deck(deck_id: int) -> None:
    """Open story dialog for the selected deck."""
    logger.debug("_generate_for_deck called for deck %d", deck_id)

    from .story_dialog import StoryWebDialog

    if not StoryWebDialog.open_if_cards(mw, deck_id):
        showInfo("No problematic cards found for this deck.")


def setup_deck_browser_menu() -> None:
    """Register the hook for deck browser context menu."""
    gui_hooks.deck_browser_will_show_options_menu.append(_on_deck_options_menu)
    logger.debug("Deck browser menu hook registered")
