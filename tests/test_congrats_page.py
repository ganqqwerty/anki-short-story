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


def test_on_overview_did_refresh_respects_session_guard():
    from anki_short_story import congrats_page

    overview = MagicMock()
    overview.mw.col = MagicMock()
    congrats_page._shown_this_session = True
    mock_open = MagicMock(return_value=True)
    story_dialog_module = ModuleType("anki_short_story.story_dialog")
    story_dialog_module.StoryWebDialog = SimpleNamespace(open_if_cards=mock_open)

    with (
        patch("anki_short_story.congrats_page.is_review_session_finished", return_value=True),
        patch.dict(sys.modules, {"anki_short_story.story_dialog": story_dialog_module}),
    ):
        congrats_page.on_overview_did_refresh(overview)

    mock_open.assert_not_called()


def test_on_overview_did_refresh_skips_when_setting_disabled():
    from anki_short_story import congrats_page

    overview = MagicMock()
    overview.mw.col = MagicMock()
    congrats_page._shown_this_session = False
    mock_open = MagicMock(return_value=True)
    story_dialog_module = ModuleType("anki_short_story.story_dialog")
    story_dialog_module.StoryWebDialog = SimpleNamespace(open_if_cards=mock_open)

    with (
        patch("anki_short_story.congrats_page.is_review_session_finished", return_value=True),
        patch.dict(sys.modules, {"anki_short_story.story_dialog": story_dialog_module}),
    ):
        sys.modules["aqt"].mw.addonManager.getConfig.return_value = {
            "show_story_on_congrats": False,
        }
        congrats_page.on_overview_did_refresh(overview)

    mock_open.assert_not_called()


def test_on_overview_did_refresh_resets_session_guard_when_not_finished():
    from anki_short_story import congrats_page

    overview = MagicMock()
    overview.mw.col = MagicMock()
    congrats_page._shown_this_session = True

    with patch("anki_short_story.congrats_page.is_review_session_finished", return_value=False):
        congrats_page.on_overview_did_refresh(overview)

    assert congrats_page._shown_this_session is False


def test_overview_bottom_link_shows_info_when_story_open_fails():
    from anki_short_story import congrats_page

    mock_open = MagicMock(return_value=False)
    story_dialog_module = ModuleType("anki_short_story.story_dialog")
    story_dialog_module.StoryWebDialog = SimpleNamespace(open_if_cards=mock_open)
    links: list[list[str]] = []
    original_handler = MagicMock(return_value=True)

    with (
        patch("anki_short_story.congrats_page.get_current_deck_id", return_value=99),
        patch.dict(sys.modules, {"anki_short_story.story_dialog": story_dialog_module}),
    ):
        wrapped = congrats_page.on_overview_will_render_bottom(original_handler, links)
        handled = wrapped("generate_story")

    assert links == [["", "generate_story", "Generate Short Story"]]
    assert handled is False
    mock_open.assert_called_once_with(sys.modules["aqt"].mw, 99)
    sys.modules["aqt.utils"].showInfo.assert_called_once_with(
        "No problematic cards found for this deck.",
    )


def test_overview_bottom_link_passes_through_other_urls():
    from anki_short_story import congrats_page

    links: list[list[str]] = []
    original_handler = MagicMock(return_value=True)

    wrapped = congrats_page.on_overview_will_render_bottom(original_handler, links)

    assert wrapped("other") is True
    original_handler.assert_called_once_with("other")
