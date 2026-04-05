"""Tests for story_dialog_commands.py - story dialog pycmd command handling."""

import os
import sys
from unittest.mock import MagicMock, patch

from anki_short_story.story_dialog_commands import (
    _parse_json_command,
    handle_story_command,
)


class TestParseJsonCommand:
    """Test JSON command payload parsing."""

    def test_valid_json(self):
        cmd = 'generate_story:[1, 2, 3]'
        raw, parsed = _parse_json_command(cmd, "generate_story:")
        assert raw == "[1, 2, 3]"
        assert parsed == [1, 2, 3]

    def test_valid_json_dict(self):
        cmd = 'tweak_story:{"prompt": "test", "story": "old"}'
        raw, parsed = _parse_json_command(cmd, "tweak_story:")
        assert raw == '{"prompt": "test", "story": "old"}'
        assert parsed == {"prompt": "test", "story": "old"}

    def test_invalid_json(self):
        cmd = "generate_story:not valid json"
        raw, parsed = _parse_json_command(cmd, "generate_story:")
        assert raw == "not valid json"
        assert parsed is None

    def test_empty_payload(self):
        cmd = "generate_story:"
        raw, parsed = _parse_json_command(cmd, "generate_story:")
        assert raw == ""
        assert parsed is None


class TestDispatchBridgeCommand:
    """Test bridge command routing and dispatch."""

    def test_open_browser_valid_card_id(self):
        eval_fn = MagicMock()
        cmd = "open_browser:12345"

        with patch("anki_short_story.story_dialog_commands.open_browser") as mock_open:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_open.assert_called_once_with(12345)

    def test_open_browser_invalid_card_id(self):
        eval_fn = MagicMock()
        cmd = "open_browser:not_a_number"

        with patch("anki_short_story.story_dialog_commands.open_browser") as mock_open:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_open.assert_not_called()

    def test_tts_download(self):
        eval_fn = MagicMock()
        cmd = "tts_download:/path/to/audio.mp3"

        with patch("anki_short_story.story_dialog_commands._handle_tts_download") as mock_dl:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_dl.assert_called_once_with("/path/to/audio.mp3")

    def test_unknown_command(self):
        eval_fn = MagicMock()
        cmd = "unknown_command:payload"

        result = handle_story_command(cmd, eval_fn)

        assert result is False

    def test_async_cmd_dispatched(self):
        eval_fn = MagicMock()
        cmd = 'async_cmd:{"id":"j1","op":"refresh_cards","payload":{}}'

        with patch("anki_short_story.story_dialog_commands._handle_async_cmd") as mock_async:
            result = handle_story_command(cmd, eval_fn, deck_id=42)

            assert result is True
            mock_async.assert_called_once()

    def test_frontend_log_dispatched(self):
        eval_fn = MagicMock()
        cmd = 'frontend_log:{"level":"info","message":"hi"}'

        with patch("anki_short_story.story_dialog_commands._handle_frontend_log") as mock_log:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_log.assert_called_once()

    def test_open_settings_dispatched(self):
        eval_fn = MagicMock()

        with patch("anki_short_story.story_dialog_commands._handle_open_settings") as mock_settings:
            result = handle_story_command("open_settings", eval_fn)

            assert result is True
            mock_settings.assert_called_once()

    def test_toggle_view_mode_dispatched(self):
        eval_fn = MagicMock()

        with patch("anki_short_story.story_dialog_commands._handle_toggle_view_mode") as mock_toggle:
            result = handle_story_command("toggle_view_mode", eval_fn, deck_id=123)

            assert result is True
            mock_toggle.assert_called_once_with()


class TestHandleTtsDownload:
    """Test _handle_tts_download directly (no background thread)."""

    def test_file_not_found_logs_warning(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        with (
            patch("os.path.isfile", return_value=False),
            patch("anki_short_story.story_dialog_commands.logger") as mock_logger,
        ):
            _handle_tts_download("/no/such/file.mp3")

        mock_logger.warning.assert_called_once()
        assert "not found" in mock_logger.warning.call_args[0][0]

    def test_user_cancels_dialog_no_copy(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        with (
            patch("os.path.isfile", return_value=True),
            patch("aqt.qt.QFileDialog") as mock_qfd,
            patch("shutil.copy2") as mock_copy,
        ):
            mock_qfd.getSaveFileName.return_value = ("", "")
            _handle_tts_download("/audio.mp3")

        mock_copy.assert_not_called()

    def test_successful_copy(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        with (
            patch("os.path.isfile", return_value=True),
            patch("aqt.qt.QFileDialog") as mock_qfd,
            patch("shutil.copy2") as mock_copy,
        ):
            mock_qfd.getSaveFileName.return_value = ("/out.mp3", "")
            _handle_tts_download("/audio.mp3")

        mock_copy.assert_called_once_with("/audio.mp3", "/out.mp3")

    def test_os_error_on_copy_logs_warning(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        with (
            patch("os.path.isfile", return_value=True),
            patch("aqt.qt.QFileDialog") as mock_qfd,
            patch("shutil.copy2", side_effect=OSError("disk full")),
            patch("anki_short_story.story_dialog_commands.logger") as mock_logger,
        ):
            mock_qfd.getSaveFileName.return_value = ("/out.mp3", "")
            _handle_tts_download("/audio.mp3")

        mock_logger.warning.assert_called()
        assert "Failed to save" in mock_logger.warning.call_args[0][0]


class TestOpenBrowserAndSettings:
    """Test open_browser and _handle_open_settings."""

    def test_open_browser_calls_browser_show(self):
        from anki_short_story.story_dialog_commands import open_browser

        mock_browser_instance = MagicMock()
        browser_ctor = MagicMock(return_value=mock_browser_instance)

        with patch.object(sys.modules["aqt.browser"], "Browser", browser_ctor):
            open_browser(12345)

        browser_ctor.assert_called_once()
        mock_browser_instance.show.assert_called_once()

    def test_handle_open_settings_schedules_dialog(self):
        from anki_short_story.story_dialog_commands import _handle_open_settings

        mock_timer = MagicMock()
        with patch.dict(sys.modules, {"aqt.qt": MagicMock(QTimer=mock_timer)}):
            _handle_open_settings()

        mock_timer.singleShot.assert_called_once()
        assert mock_timer.singleShot.call_args[0][0] == 0

    def test_handle_open_settings_calls_on_settings_closed(self):
        """After settings dialog closes, the on_settings_closed callback fires."""
        from anki_short_story.story_dialog_commands import _handle_open_settings

        mock_timer = MagicMock()
        reload_cb = MagicMock()

        with patch.dict(sys.modules, {"aqt.qt": MagicMock(QTimer=mock_timer)}):
            _handle_open_settings(on_settings_closed=reload_cb)

        # Extract the deferred callback
        callback = mock_timer.singleShot.call_args[0][1]

        with patch("anki_short_story.settings.SettingsDialog") as mock_sd:
            callback()
            mock_sd.assert_called_once()
            mock_sd.return_value.exec.assert_called_once()
            reload_cb.assert_called_once()

    def test_handle_open_settings_no_callback_when_none(self):
        """No error when on_settings_closed is None."""
        from anki_short_story.story_dialog_commands import _handle_open_settings

        mock_timer = MagicMock()

        with patch.dict(sys.modules, {"aqt.qt": MagicMock(QTimer=mock_timer)}):
            _handle_open_settings(on_settings_closed=None)

        callback = mock_timer.singleShot.call_args[0][1]

        with patch("anki_short_story.settings.SettingsDialog"):
            callback()  # Should not raise


class TestGetTtsTempDir:
    """Test _get_tts_temp_dir."""

    def test_returns_profile_subfolder_and_creates_dir(self):
        from anki_short_story.story_dialog_commands import _get_tts_temp_dir

        mw = sys.modules["aqt"].mw
        mw.pm.profileFolder.return_value = "/profile"

        with patch("os.makedirs") as mock_makedirs:
            result = _get_tts_temp_dir()

        assert result == os.path.join("/profile", "temp", "anki_short_story")
        mock_makedirs.assert_called_once_with(result, exist_ok=True)


class TestToggleViewMode:
    """Test toggle_view_mode command dispatch and handler."""

    def test_toggle_switches_compact_to_detailed(self):
        """Handler flips card_view_mode from compact to detailed and saves."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "compact"}
        mw.addonManager.writeConfig.reset_mock()

        _handle_toggle_view_mode()

        mw.addonManager.writeConfig.assert_called_once()
        saved_config = mw.addonManager.writeConfig.call_args[0][1]
        assert saved_config["card_view_mode"] == "detailed"

    def test_toggle_switches_detailed_to_compact(self):
        """Handler flips card_view_mode from detailed to compact and saves."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "detailed"}
        mw.addonManager.writeConfig.reset_mock()

        _handle_toggle_view_mode()

        mw.addonManager.writeConfig.assert_called_once()
        saved_config = mw.addonManager.writeConfig.call_args[0][1]
        assert saved_config["card_view_mode"] == "compact"

    def test_toggle_is_config_only(self):
        """Toggle only persists config — no eval_fn call (Svelte handles UI)."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "compact"}
        mw.addonManager.writeConfig.reset_mock()

        # Handler takes no eval_fn — confirm it only does config persistence
        _handle_toggle_view_mode()

        mw.addonManager.writeConfig.assert_called_once()
