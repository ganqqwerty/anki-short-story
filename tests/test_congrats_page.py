import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch


def test_on_overview_did_refresh_opens_story_dialog_even_without_initial_matches():
    from anki_short_story import congrats_page

    overview = MagicMock()
    overview.mw.col = MagicMock()
    deck_id = 42

    congrats_page._shown_this_session = False
    mock_open = MagicMock(return_value=True)
    story_dialog_module = ModuleType("anki_short_story.story_dialog")
    story_dialog_module.StoryWebDialog = SimpleNamespace(open_if_cards=mock_open)

    with (
        patch("anki_short_story.congrats_page.is_review_session_finished", return_value=True),
        patch("anki_short_story.congrats_page.get_current_deck_id", return_value=deck_id),
        patch.dict(sys.modules, {"anki_short_story.story_dialog": story_dialog_module}),
    ):
        config = {"show_story_on_congrats": True}
        sys.modules["aqt"].mw.addonManager.getConfig.return_value = config
        congrats_page.on_overview_did_refresh(overview)

    mock_open.assert_called_once_with(sys.modules["aqt"].mw, deck_id)
