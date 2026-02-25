"""Tests for reset-to-defaults functionality in settings commands."""

from unittest.mock import MagicMock, patch

from anki_short_story.settings.commands import _handle_reset_defaults

# ---------------------------------------------------------------------------
# _handle_reset_defaults (settings/commands.py)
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
