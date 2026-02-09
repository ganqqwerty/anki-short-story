"""Tests for reset-to-defaults functionality across settings tabs."""

from unittest.mock import MagicMock, patch

from anki_short_story.settings import _on_reset_all
from anki_short_story.settings.ai_tab import (
    DEFAULT_TEMPLATE,
    _get_default_prompt_template,
)
from anki_short_story.settings.tweaks_tab import (
    DEFAULT_TWEAKS,
    TweaksWidgets,
    _restore_defaults,
)

# ---------------------------------------------------------------------------
# _get_default_prompt_template (ai_tab.py)
# ---------------------------------------------------------------------------


class TestGetDefaultPromptTemplate:
    """_get_default_prompt_template loads from config.json, falls back to constant."""

    @patch("aqt.mw")
    def test_returns_prompt_from_config_json(self, mock_mw) -> None:
        mock_mw.addonManager.addonConfigDefaults.return_value = {
            "llm": {"prompt_template": "Custom default prompt"}
        }
        assert _get_default_prompt_template() == "Custom default prompt"

    @patch("aqt.mw")
    def test_falls_back_when_config_missing(self, mock_mw) -> None:
        mock_mw.addonManager.addonConfigDefaults.return_value = None
        assert _get_default_prompt_template() == DEFAULT_TEMPLATE

    @patch("aqt.mw")
    def test_falls_back_when_llm_key_missing(self, mock_mw) -> None:
        mock_mw.addonManager.addonConfigDefaults.return_value = {}
        assert _get_default_prompt_template() == DEFAULT_TEMPLATE

    @patch("aqt.mw")
    def test_falls_back_when_prompt_template_key_missing(self, mock_mw) -> None:
        mock_mw.addonManager.addonConfigDefaults.return_value = {"llm": {"model": "gpt-4o"}}
        assert _get_default_prompt_template() == DEFAULT_TEMPLATE


# ---------------------------------------------------------------------------
# _restore_defaults (tweaks_tab.py)
# ---------------------------------------------------------------------------


class TestRestoreTweakDefaults:
    """_restore_defaults loads tweaks from config.json, falls back to DEFAULT_TWEAKS."""

    @patch("anki_short_story.settings.tweaks_tab._add_tweak_row")
    @patch("aqt.mw")
    def test_uses_config_json_tweaks(self, mock_mw, mock_add_row) -> None:
        config_tweaks = [{"label": "Custom", "prompt": "Custom prompt"}]
        mock_mw.addonManager.addonConfigDefaults.return_value = {"tweaks": config_tweaks}

        widgets = TweaksWidgets(layout=MagicMock())
        _restore_defaults(widgets)

        mock_add_row.assert_called_once_with(widgets, "Custom", "Custom prompt")

    @patch("anki_short_story.settings.tweaks_tab._add_tweak_row")
    @patch("aqt.mw")
    def test_falls_back_when_config_missing(self, mock_mw, mock_add_row) -> None:
        mock_mw.addonManager.addonConfigDefaults.return_value = None

        widgets = TweaksWidgets(layout=MagicMock())
        _restore_defaults(widgets)

        assert mock_add_row.call_count == len(DEFAULT_TWEAKS)

    @patch("anki_short_story.settings.tweaks_tab._add_tweak_row")
    @patch("aqt.mw")
    def test_falls_back_when_tweaks_key_missing(self, mock_mw, mock_add_row) -> None:
        mock_mw.addonManager.addonConfigDefaults.return_value = {"llm": {}}

        widgets = TweaksWidgets(layout=MagicMock())
        _restore_defaults(widgets)

        assert mock_add_row.call_count == len(DEFAULT_TWEAKS)

    @patch("anki_short_story.settings.tweaks_tab._add_tweak_row")
    @patch("aqt.mw")
    def test_clears_existing_rows(self, mock_mw, mock_add_row) -> None:
        mock_mw.addonManager.addonConfigDefaults.return_value = {"tweaks": []}

        existing_row = MagicMock()
        widgets = TweaksWidgets(layout=MagicMock(), rows=[existing_row])
        _restore_defaults(widgets)

        existing_row.group.setParent.assert_called_once_with(None)
        existing_row.group.deleteLater.assert_called_once()
        assert widgets.rows == []


# ---------------------------------------------------------------------------
# _on_reset_all (settings/__init__.py)
# ---------------------------------------------------------------------------


class TestResetAllSettings:
    """_on_reset_all writes defaults and closes dialog on confirmation."""

    @patch("anki_short_story.settings.QMessageBox")
    @patch("anki_short_story.settings.mw")
    def test_writes_defaults_on_confirm(self, mock_mw, mock_msgbox) -> None:
        defaults = {"llm": {"api_key": ""}, "mappings": {}}
        mock_mw.addonManager.addonConfigDefaults.return_value = defaults
        mock_msgbox.StandardButton.Yes = 1
        mock_msgbox.StandardButton.No = 0
        mock_msgbox.warning.return_value = 1

        dialog = MagicMock()
        _on_reset_all(dialog)

        write_call = mock_mw.addonManager.writeConfig.call_args
        assert write_call[0][1] == defaults
        dialog.reject.assert_called_once()

    @patch("anki_short_story.settings.QMessageBox")
    @patch("anki_short_story.settings.mw")
    def test_does_nothing_on_cancel(self, mock_mw, mock_msgbox) -> None:
        defaults = {"llm": {"api_key": ""}}
        mock_mw.addonManager.addonConfigDefaults.return_value = defaults
        mock_msgbox.StandardButton.Yes = 1
        mock_msgbox.StandardButton.No = 0
        mock_msgbox.warning.return_value = 0

        dialog = MagicMock()
        _on_reset_all(dialog)

        mock_mw.addonManager.writeConfig.assert_not_called()
        dialog.reject.assert_not_called()

    @patch("anki_short_story.settings.QMessageBox")
    @patch("anki_short_story.settings.mw")
    def test_warns_when_defaults_unavailable(self, mock_mw, mock_msgbox) -> None:
        mock_mw.addonManager.addonConfigDefaults.return_value = None

        dialog = MagicMock()
        _on_reset_all(dialog)

        mock_msgbox.warning.assert_called_once()
        mock_mw.addonManager.writeConfig.assert_not_called()
        dialog.reject.assert_not_called()
