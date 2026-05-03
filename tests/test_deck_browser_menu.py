from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch


def test_on_deck_options_menu_registers_action():
    from anki_short_story import deck_browser_menu

    menu = MagicMock()
    action = MagicMock()
    menu.addAction.return_value = action

    deck_browser_menu._on_deck_options_menu(menu, 42)

    menu.addAction.assert_called_once_with("Generate Short Story")
    sys.modules["aqt.qt"].qconnect.assert_called_once()


def test_generate_for_deck_shows_fallback_when_story_opening_fails():
    from anki_short_story import deck_browser_menu

    mock_open = MagicMock(return_value=False)
    story_dialog_module = ModuleType("anki_short_story.story_dialog")
    story_dialog_module.StoryWebDialog = SimpleNamespace(open_if_cards=mock_open)

    with patch.dict(sys.modules, {"anki_short_story.story_dialog": story_dialog_module}):
        deck_browser_menu._generate_for_deck(42)

    mock_open.assert_called_once_with(sys.modules["aqt"].mw, 42)
    sys.modules["aqt.utils"].showInfo.assert_called_once_with(
        "No problematic cards found for this deck.",
    )


def test_setup_deck_browser_menu_registers_hook():
    from anki_short_story import deck_browser_menu

    deck_browser_menu.setup_deck_browser_menu()

    sys.modules["aqt.gui_hooks"].deck_browser_will_show_options_menu.append.assert_called_once_with(
        deck_browser_menu._on_deck_options_menu,
    )
