"""Tests for story_dialog_commands.py - story dialog pycmd command handling."""

import json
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

    def test_generate_story_with_card_ids(self):
        eval_fn = MagicMock()
        cmd = "generate_story:[1, 2, 3]"

        with patch("anki_short_story.story_dialog_commands._handle_generate") as mock_gen:
            result = handle_story_command(cmd, eval_fn, deck_id=123)

            assert result is True
            mock_gen.assert_called_once_with([1, 2, 3], eval_fn, 123)

    def test_generate_story_with_null(self):
        eval_fn = MagicMock()
        cmd = "generate_story:null"

        with patch("anki_short_story.story_dialog_commands._handle_generate") as mock_gen:
            result = handle_story_command(cmd, eval_fn, deck_id=456)

            assert result is True
            mock_gen.assert_called_once_with(None, eval_fn, 456)

    def test_generate_story_invalid_json(self):
        eval_fn = MagicMock()
        cmd = "generate_story:bad json"

        with patch("anki_short_story.story_dialog_commands._handle_generate") as mock_gen:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_gen.assert_called_once_with(None, eval_fn, None)

    def test_tweak_story_valid(self):
        eval_fn = MagicMock()
        payload = {"prompt": "Make it shorter", "story": "Once upon a time..."}
        cmd = f"tweak_story:{json.dumps(payload)}"

        with patch("anki_short_story.story_dialog_commands._handle_tweak") as mock_tweak:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_tweak.assert_called_once_with(payload, eval_fn)

    def test_tweak_story_invalid_payload(self):
        eval_fn = MagicMock()
        cmd = "tweak_story:not a dict"

        with patch("anki_short_story.story_dialog_commands._handle_tweak") as mock_tweak:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_tweak.assert_not_called()

    def test_refresh_cards_valid(self):
        eval_fn = MagicMock()
        payload = {"excluded_cids": [1, 2]}
        cmd = f"refresh_cards:{json.dumps(payload)}"

        with patch("anki_short_story.story_dialog_commands._handle_refresh_cards") as mock_refresh:
            result = handle_story_command(cmd, eval_fn, deck_id=789)

            assert result is True
            mock_refresh.assert_called_once_with(payload, eval_fn, 789)

    def test_refresh_cards_invalid_payload(self):
        eval_fn = MagicMock()
        cmd = "refresh_cards:[1,2,3]"  # array instead of dict

        with patch("anki_short_story.story_dialog_commands._handle_refresh_cards") as mock_refresh:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_refresh.assert_not_called()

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

    def test_tts_play_valid(self):
        eval_fn = MagicMock()
        cmd = 'tts_play:"Hello world"'

        with patch("anki_short_story.story_dialog_commands._handle_tts_play") as mock_play:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_play.assert_called_once_with("Hello world", eval_fn)

    def test_tts_play_invalid_payload(self):
        eval_fn = MagicMock()
        cmd = "tts_play:[1,2,3]"  # array instead of string

        with patch("anki_short_story.story_dialog_commands._handle_tts_play") as mock_play:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_play.assert_not_called()

    def test_tts_download(self):
        eval_fn = MagicMock()
        cmd = "tts_download:/path/to/audio.mp3"

        with patch("anki_short_story.story_dialog_commands._handle_tts_download") as mock_dl:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_dl.assert_called_once_with("/path/to/audio.mp3", eval_fn)

    def test_unknown_command(self):
        eval_fn = MagicMock()
        cmd = "unknown_command:payload"

        result = handle_story_command(cmd, eval_fn)

        assert result is False


class TestHandleGenerate:
    """Test story generation handler."""

    def test_generate_with_card_ids(self):
        from anki_short_story.story_dialog_commands import _handle_generate

        eval_fn = MagicMock()
        card_ids = [1, 2, 3]

        with patch("anki_short_story.story_dialog_commands.threading.Thread") as MockThread:
            _handle_generate(card_ids, eval_fn, deck_id=123)

            MockThread.assert_called_once()
            assert MockThread.call_args[1]["daemon"] is True
            MockThread.return_value.start.assert_called_once()

    def test_generate_with_none(self):
        from anki_short_story.story_dialog_commands import _handle_generate

        eval_fn = MagicMock()

        with patch("anki_short_story.story_dialog_commands.threading.Thread") as MockThread:
            _handle_generate(None, eval_fn, deck_id=None)

            MockThread.assert_called_once()
            MockThread.return_value.start.assert_called_once()


class TestHandleRefreshCards:
    """Test card refresh handler."""

    def test_refresh_with_excluded_cards(self):
        from anki_short_story.story_dialog_commands import _handle_refresh_cards

        eval_fn = MagicMock()
        payload = {"excluded_cids": [1, 2, 3]}

        with patch("anki_short_story.story_dialog_commands.threading.Thread") as MockThread:
            _handle_refresh_cards(payload, eval_fn, deck_id=456)

            MockThread.assert_called_once()
            MockThread.return_value.start.assert_called_once()


class TestHandleTTSPlay:
    """Test TTS playback handler."""

    def test_tts_play(self):
        from anki_short_story.story_dialog_commands import _handle_tts_play

        eval_fn = MagicMock()
        text = "Hello world"

        with patch("anki_short_story.story_dialog_commands.threading.Thread") as MockThread:
            _handle_tts_play(text, eval_fn)

            MockThread.assert_called_once()
            assert MockThread.call_args[1]["daemon"] is True
            MockThread.return_value.start.assert_called_once()


class TestRegenerateHoboPrompt:
    """Test Hobo Mode prompt regeneration."""

    def test_regenerate_hobo_prompt_dispatched(self):
        """Test that regenerate_hobo_prompt command is dispatched correctly."""
        eval_fn = MagicMock()
        cmd = "regenerate_hobo_prompt:[123, 456]"

        with patch("anki_short_story.story_dialog_commands._handle_regenerate_hobo_prompt") as mock_regen:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_regen.assert_called_once_with([123, 456], eval_fn)

    def test_regenerate_hobo_prompt_invalid_payload(self):
        """Test that invalid payload doesn't call handler."""
        eval_fn = MagicMock()
        cmd = 'regenerate_hobo_prompt:"not a list"'

        with patch("anki_short_story.story_dialog_commands._handle_regenerate_hobo_prompt") as mock_regen:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_regen.assert_not_called()

    def test_regenerate_hobo_prompt_empty_list(self):
        """Test that empty card list doesn't call handler."""
        eval_fn = MagicMock()
        cmd = "regenerate_hobo_prompt:[]"

        with patch("anki_short_story.story_dialog_commands._handle_regenerate_hobo_prompt") as mock_regen:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_regen.assert_not_called()

    def test_handle_regenerate_hobo_prompt(self):
        """Test that handler spawns background thread."""
        from anki_short_story.story_dialog_commands import (
            _handle_regenerate_hobo_prompt,
        )

        eval_fn = MagicMock()
        card_ids = [1, 2, 3]

        with patch("anki_short_story.story_dialog_commands.threading.Thread") as MockThread:
            _handle_regenerate_hobo_prompt(card_ids, eval_fn)

            MockThread.assert_called_once()
            assert MockThread.call_args[1]["daemon"] is True
            MockThread.return_value.start.assert_called_once()


