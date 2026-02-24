"""Tests for reset-to-defaults functionality across settings tabs."""

from unittest.mock import MagicMock, patch

from anki_short_story.settings.bridge import _handle_reset_defaults
from anki_short_story.settings.tweaks_tab import (
    DEFAULT_TWEAKS,
    TweaksWidgets,
    _restore_defaults,
)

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
# _handle_reset_defaults (settings/bridge.py)
# ---------------------------------------------------------------------------


class TestResetAllSettings:
    """_handle_reset_defaults writes defaults and closes dialog on confirmation."""

    @patch("aqt.qt.QMessageBox")
    @patch("aqt.mw")
    def test_writes_defaults_on_confirm(self, mock_mw, mock_msgbox) -> None:
        defaults = {"llm": {"api_key": ""}, "mappings": {}}
        mock_mw.addonManager.addonConfigDefaults.return_value = defaults
        mock_msgbox.StandardButton.Yes = 1
        mock_msgbox.StandardButton.No = 0
        mock_msgbox.warning.return_value = 1

        dialog = MagicMock()
        eval_fn = MagicMock()
        _handle_reset_defaults(eval_fn, dialog)

        write_call = mock_mw.addonManager.writeConfig.call_args
        assert write_call[0][1] == defaults
        dialog.reject.assert_called_once()

    @patch("aqt.qt.QMessageBox")
    @patch("aqt.mw")
    def test_does_nothing_on_cancel(self, mock_mw, mock_msgbox) -> None:
        defaults = {"llm": {"api_key": ""}}
        mock_mw.addonManager.addonConfigDefaults.return_value = defaults
        mock_msgbox.StandardButton.Yes = 1
        mock_msgbox.StandardButton.No = 0
        mock_msgbox.warning.return_value = 0

        dialog = MagicMock()
        eval_fn = MagicMock()
        _handle_reset_defaults(eval_fn, dialog)

        mock_mw.addonManager.writeConfig.assert_not_called()
        dialog.reject.assert_not_called()

    @patch("aqt.qt.QMessageBox")
    @patch("aqt.mw")
    def test_warns_when_defaults_unavailable(self, mock_mw, mock_msgbox) -> None:
        mock_mw.addonManager.addonConfigDefaults.return_value = None

        dialog = MagicMock()
        eval_fn = MagicMock()
        _handle_reset_defaults(eval_fn, dialog)

        mock_msgbox.warning.assert_called_once()
        mock_mw.addonManager.writeConfig.assert_not_called()
        dialog.reject.assert_not_called()
