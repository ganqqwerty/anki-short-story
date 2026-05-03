from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch


def test_on_reviewer_context_menu_registers_action():
    from anki_short_story import reviewer_menu

    reviewer = MagicMock()
    menu = MagicMock()
    action = MagicMock()
    menu.addAction.return_value = action

    reviewer_menu.on_reviewer_context_menu(reviewer, menu)

    menu.addAction.assert_called_once_with("Generate Short Story")
    sys.modules["aqt.qt"].qconnect.assert_called_once()


def test_generate_from_reviewer_shows_info_when_no_card():
    from anki_short_story import reviewer_menu

    reviewer = SimpleNamespace(card=None)
    reviewer_menu._generate_from_reviewer(reviewer)

    sys.modules["aqt.utils"].showInfo.assert_called_once_with("No card is being reviewed.")


def test_generate_from_reviewer_shows_fallback_when_story_opening_fails():
    from anki_short_story import reviewer_menu

    reviewer = SimpleNamespace(card=SimpleNamespace(did=77))
    mock_open = MagicMock(return_value=False)
    story_dialog_module = ModuleType("anki_short_story.story_dialog")
    story_dialog_module.StoryWebDialog = SimpleNamespace(open_if_cards=mock_open)

    with patch.dict(sys.modules, {"anki_short_story.story_dialog": story_dialog_module}):
        reviewer_menu._generate_from_reviewer(reviewer)

    mock_open.assert_called_once_with(sys.modules["aqt"].mw, 77)
    sys.modules["aqt.utils"].showInfo.assert_called_once_with(
        "No problematic cards found for this deck.",
    )


def test_setup_reviewer_menu_registers_hook():
    from anki_short_story import reviewer_menu

    reviewer_menu.setup_reviewer_menu()

    sys.modules["aqt.gui_hooks"].reviewer_will_show_context_menu.append.assert_called_once_with(
        reviewer_menu.on_reviewer_context_menu,
    )
