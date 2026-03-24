"""Tests for story_dialog_commands.py - story dialog pycmd command handling."""

import json
import os
import sys
from unittest.mock import MagicMock, patch


class _ImmediateThread:
    """Drop-in for threading.Thread that runs the target synchronously in start()."""

    def __init__(self, target, daemon=True):
        self._target = target

    def start(self):
        self._target()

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


# ---------------------------------------------------------------------------
# Thread-body execution tests
# ---------------------------------------------------------------------------


class TestHandleGenerateExecution:
    """Test _handle_generate thread body runs correctly."""

    def setup_method(self):
        self._mw = sys.modules["aqt"].mw
        self._mw.taskman.run_on_main.side_effect = lambda fn: fn()
        self._mw.addonManager.getConfig.return_value = {}
        self._mw.col = MagicMock()

    def teardown_method(self):
        self._mw.taskman.run_on_main.side_effect = None
        self._mw.addonManager.getConfig.return_value = {}

    def test_success_story_updates_dom(self):
        from anki_short_story.story_dialog_commands import _handle_generate

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.generate_story", return_value=("my story", "the prompt", None, False)),
            patch("anki_short_story.story_service.get_card_data_by_ids", return_value=[]),
        ):
            _handle_generate([1, 2], eval_fn, deck_id=123)

        joined = " ".join(eval_calls)
        assert "story-result" in joined
        assert "onStoryComplete(true)" in joined

    def test_error_updates_dom(self):
        from anki_short_story.story_dialog_commands import _handle_generate

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.generate_story", return_value=(None, None, "API failed", False)),
        ):
            _handle_generate(None, eval_fn, deck_id=None)

        joined = " ".join(eval_calls)
        assert "Error: API failed" in joined
        assert "onStoryComplete(false)" in joined

    def test_story_html_not_escaped(self):
        """HTML in story is NOT escaped - LLM output is trusted."""
        from anki_short_story.story_dialog_commands import _handle_generate

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        story_with_html = '<span class="story-word" onclick="openBrowser(123)">cat</span>'

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.generate_story", return_value=(story_with_html, "p", None, False)),
            patch("anki_short_story.story_service.get_card_data_by_ids", return_value=[]),
        ):
            _handle_generate([1], eval_fn, deck_id=1)

        joined = " ".join(eval_calls)
        # HTML tags are preserved (not escaped) - allows LLM-generated clickable spans
        assert '<span class=' in joined
        assert '&lt;span' not in joined

    def test_sets_window_conversation(self):
        from anki_short_story.story_dialog_commands import _handle_generate

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.generate_story", return_value=("story text", "the prompt", None, False)),
            patch("anki_short_story.story_service.get_card_data_by_ids", return_value=[]),
        ):
            _handle_generate([1], eval_fn, deck_id=1)

        joined = " ".join(eval_calls)
        assert "window.storyConversation" in joined

    def test_skips_get_card_data_when_card_ids_is_none(self):
        from anki_short_story.story_dialog_commands import _handle_generate

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.generate_story", return_value=("story", "p", None, False)),
            patch("anki_short_story.story_service.get_card_data_by_ids") as mock_get,
        ):
            _handle_generate(None, MagicMock(), deck_id=1)
            mock_get.assert_not_called()

    def test_missing_both_story_and_error_no_eval(self):
        from anki_short_story.story_dialog_commands import _handle_generate

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.generate_story", return_value=(None, None, None, False)),
        ):
            _handle_generate(None, eval_fn, deck_id=None)

        assert eval_calls == []


class TestHandleTweakExecution:
    """Test _handle_tweak thread body runs correctly."""

    def setup_method(self):
        self._mw = sys.modules["aqt"].mw
        self._mw.taskman.run_on_main.side_effect = lambda fn: fn()
        self._mw.addonManager.getConfig.return_value = {}

    def teardown_method(self):
        self._mw.taskman.run_on_main.side_effect = None

    def test_missing_conversation_returns_early(self):
        from anki_short_story.story_dialog_commands import _handle_tweak

        with patch("anki_short_story.story_dialog_commands.threading.Thread") as mock_thread:
            _handle_tweak({"tweak_prompt": "shorter"}, MagicMock())
            mock_thread.assert_not_called()

    def test_missing_tweak_prompt_returns_early(self):
        from anki_short_story.story_dialog_commands import _handle_tweak

        with patch("anki_short_story.story_dialog_commands.threading.Thread") as mock_thread:
            _handle_tweak({"conversation": [{"role": "user", "content": "hi"}]}, MagicMock())
            mock_thread.assert_not_called()

    def test_success_updates_dom(self):
        from anki_short_story.story_dialog_commands import _handle_tweak

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731
        payload = {
            "conversation": [{"role": "user", "content": "hello"}],
            "tweak_prompt": "Make it shorter",
        }

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.refine_story", return_value=("tweaked story", [], None, False)),
        ):
            _handle_tweak(payload, eval_fn)

        joined = " ".join(eval_calls)
        assert "story-result" in joined
        assert "onStoryComplete(true)" in joined

    def test_error_updates_dom(self):
        from anki_short_story.story_dialog_commands import _handle_tweak

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731
        payload = {
            "conversation": [{"role": "user", "content": "hello"}],
            "tweak_prompt": "Make it shorter",
        }

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.refine_story", return_value=(None, None, "refine error", False)),
        ):
            _handle_tweak(payload, eval_fn)

        joined = " ".join(eval_calls)
        assert "Error:" in joined
        assert "onStoryComplete(false)" in joined

    def test_tweak_html_not_escaped(self):
        """HTML in tweaked story is NOT escaped - LLM output is trusted."""
        from anki_short_story.story_dialog_commands import _handle_tweak

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731
        payload = {
            "conversation": [{"role": "user", "content": "hello"}],
            "tweak_prompt": "Make it shorter",
        }

        story_with_html = '<span class="story-word" onclick="openBrowser(456)">dog</span>'

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.refine_story", return_value=(story_with_html, [], None, False)),
        ):
            _handle_tweak(payload, eval_fn)

        joined = " ".join(eval_calls)
        # HTML tags are preserved (not escaped) - allows LLM-generated clickable spans
        assert '<span class=' in joined
        assert '&lt;span' not in joined


class TestHandleRefreshCardsExecution:
    """Test _handle_refresh_cards thread body runs correctly."""

    def setup_method(self):
        self._mw = sys.modules["aqt"].mw
        self._mw.taskman.run_on_main.side_effect = lambda fn: fn()
        self._mw.addonManager.getConfig.return_value = {}
        self._mw.col = MagicMock()

    def teardown_method(self):
        self._mw.taskman.run_on_main.side_effect = None

    def test_success_calls_on_cards_refreshed(self):
        from anki_short_story.story_dialog_commands import _handle_refresh_cards

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_cards_for_story_with_strategy", return_value=([], [])),
        ):
            _handle_refresh_cards({}, eval_fn, deck_id=1)

        joined = " ".join(eval_calls)
        assert "window.onCardsRefreshed(" in joined

    def test_passes_strategy_and_days_back(self):
        from anki_short_story.story_dialog_commands import _handle_refresh_cards

        payload = {"strategy": "hardest", "days_back": 3, "suspended": "include"}

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_cards_for_story_with_strategy", return_value=([], [])) as mock_get,
        ):
            _handle_refresh_cards(payload, MagicMock(), deck_id=1)

        call_kwargs = mock_get.call_args[1]
        assert call_kwargs["strategy"] == "hardest"
        assert call_kwargs["days_back"] == 3

    def test_uses_defaults_when_payload_empty(self):
        from anki_short_story.story_dialog_commands import _handle_refresh_cards

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_cards_for_story_with_strategy", return_value=([], [])) as mock_get,
        ):
            _handle_refresh_cards({}, MagicMock(), deck_id=None)

        call_kwargs = mock_get.call_args[1]
        assert call_kwargs["strategy"] == "most_fails"
        assert call_kwargs["days_back"] == 0


class TestHandleRefreshCardsLimit:
    """Test limit parameter forwarding in _handle_refresh_cards."""

    def setup_method(self):
        self._mw = sys.modules["aqt"].mw
        self._mw.taskman.run_on_main.side_effect = lambda fn: fn()
        self._mw.addonManager.getConfig.return_value = {}
        self._mw.col = MagicMock()

    def teardown_method(self):
        self._mw.taskman.run_on_main.side_effect = None

    def test_passes_limit_to_service_when_in_payload(self):
        from anki_short_story.story_dialog_commands import _handle_refresh_cards

        payload = {"strategy": "most_fails", "days_back": 0, "suspended": "exclude", "limit": 15}

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_cards_for_story_with_strategy", return_value=([], [])) as mock_get,
        ):
            _handle_refresh_cards(payload, MagicMock(), deck_id=1)

        assert mock_get.call_args[1]["limit"] == 15

    def test_omits_limit_when_not_in_payload(self):
        from anki_short_story.story_dialog_commands import _handle_refresh_cards

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_cards_for_story_with_strategy", return_value=([], [])) as mock_get,
        ):
            _handle_refresh_cards({}, MagicMock(), deck_id=1)

        # limit should not be in kwargs (service falls back to config default)
        assert "limit" not in mock_get.call_args[1] or mock_get.call_args[1]["limit"] is None


class TestLimitCoexistence:
    """Test limit works alongside other controls."""

    def setup_method(self):
        self._mw = sys.modules["aqt"].mw
        self._mw.taskman.run_on_main.side_effect = lambda fn: fn()
        self._mw.addonManager.getConfig.return_value = {}
        self._mw.col = MagicMock()

    def teardown_method(self):
        self._mw.taskman.run_on_main.side_effect = None

    def test_limit_with_strategy_both_forwarded(self):
        from anki_short_story.story_dialog_commands import _handle_refresh_cards

        payload = {"strategy": "hardest", "days_back": 2, "suspended": "include", "limit": 20}

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_cards_for_story_with_strategy", return_value=([], [])) as mock_get,
        ):
            _handle_refresh_cards(payload, MagicMock(), deck_id=1)

        call_kwargs = mock_get.call_args[1]
        assert call_kwargs["strategy"] == "hardest"
        assert call_kwargs["limit"] == 20

    def test_generate_after_limit_refresh_uses_refreshed_cards(self):
        from anki_short_story.story_dialog_commands import (
            _handle_generate,
            _handle_refresh_cards,
        )

        fake_cards = [
            {"card_id": i, "word": f"w{i}", "definition": f"d{i}", "sentence": f"s{i}", "again_count": "1"}
            for i in range(3)
        ]
        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_cards_for_story_with_strategy", return_value=(fake_cards, [])),
        ):
            _handle_refresh_cards({"limit": 3}, eval_fn, deck_id=1)

        # Verify onCardsRefreshed was called with 3 cards
        joined = " ".join(eval_calls)
        assert "onCardsRefreshed(" in joined

        # Now generate with those card IDs
        eval_calls.clear()
        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.generate_story", return_value=("story", "prompt", None, False)),
            patch("anki_short_story.story_service.get_card_data_by_ids", return_value=fake_cards),
        ):
            _handle_generate([0, 1, 2], eval_fn, deck_id=1)

        joined = " ".join(eval_calls)
        assert "onStoryComplete(true)" in joined

    def test_limit_refresh_returns_updated_cards_via_eval(self):
        from anki_short_story.story_dialog_commands import _handle_refresh_cards

        fake_cards = [
            {"card_id": 10, "word": "hello", "definition": "greeting", "sentence": "hello world", "again_count": "2"},
        ]
        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_cards_for_story_with_strategy", return_value=(fake_cards, [])),
        ):
            _handle_refresh_cards({"limit": 1}, eval_fn, deck_id=1)

        joined = " ".join(eval_calls)
        assert "onCardsRefreshed(" in joined
        assert '"word": "hello"' in joined


class TestHandleRegenerateHoboPromptExecution:
    """Test _handle_regenerate_hobo_prompt thread body runs correctly."""

    def setup_method(self):
        self._mw = sys.modules["aqt"].mw
        self._mw.taskman.run_on_main.side_effect = lambda fn: fn()
        self._mw.addonManager.getConfig.return_value = {}
        self._mw.col = MagicMock()

    def teardown_method(self):
        self._mw.taskman.run_on_main.side_effect = None
        self._mw.addonManager.getConfig.return_value = {}

    def test_success_calls_on_hobo_prompt_regenerated(self):
        from anki_short_story.story_dialog_commands import (
            _handle_regenerate_hobo_prompt,
        )

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_card_data_by_ids", return_value=[]),
            patch("anki_short_story.story_service.render_story_prompt", return_value="my prompt"),
        ):
            _handle_regenerate_hobo_prompt([1, 2], eval_fn)

        joined = " ".join(eval_calls)
        assert "window.onHoboPromptRegenerated(" in joined

    def test_fallback_when_render_returns_none(self):
        from anki_short_story.story_dialog_commands import (
            _handle_regenerate_hobo_prompt,
        )

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_card_data_by_ids", return_value=[]),
            patch("anki_short_story.story_service.render_story_prompt", return_value=None),
        ):
            _handle_regenerate_hobo_prompt([1], eval_fn)

        joined = " ".join(eval_calls)
        assert "Error:" in joined

    def test_uses_default_prompt_when_config_missing(self):
        from anki_short_story.story_dialog_commands import (
            _handle_regenerate_hobo_prompt,
        )
        from anki_short_story.story_service import DEFAULT_PROMPT

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.story_service.get_card_data_by_ids", return_value=[]),
            patch("anki_short_story.story_service.render_story_prompt", return_value="ok") as mock_render,
        ):
            _handle_regenerate_hobo_prompt([1], MagicMock())

        assert mock_render.call_args[0][1] == DEFAULT_PROMPT


class TestHandleTtsPlayExecution:
    """Test _handle_tts_play thread body runs correctly."""

    def setup_method(self):
        self._mw = sys.modules["aqt"].mw
        self._mw.taskman.run_on_main.side_effect = lambda fn: fn()
        self._mw.addonManager.getConfig.return_value = {}

    def teardown_method(self):
        self._mw.taskman.run_on_main.side_effect = None
        self._mw.addonManager.getConfig.return_value = {}

    def test_success_calls_on_tts_ready(self):
        import base64

        from anki_short_story.story_dialog_commands import _handle_tts_play

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731
        audio_data = b"audio bytes"
        expected_b64 = base64.b64encode(audio_data).decode("ascii")

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.tts.generate_speech", return_value=(audio_data, None)),
            patch("anki_short_story.tts.save_tts_audio", return_value="/tmp/audio.mp3"),
            patch("anki_short_story.tts.cleanup_tts_files"),
            patch("anki_short_story.tts.get_audio_mime_type", return_value="audio/mpeg"),
            patch("anki_short_story.story_dialog_commands._get_tts_temp_dir", return_value="/tmp"),
        ):
            _handle_tts_play("hello world", eval_fn)

        joined = " ".join(eval_calls)
        assert "onTTSReady(" in joined
        assert expected_b64 in joined

    def test_elevenlabs_uses_voice_name(self):
        from anki_short_story.story_dialog_commands import _handle_tts_play

        self._mw.addonManager.getConfig.return_value = {
            "tts": {
                "provider": "elevenlabs",
                "elevenlabs": {"voice_id": "v123", "voice_name": "Rachel"},
            }
        }
        mock_save = MagicMock(return_value="/tmp/r.mp3")

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.tts.generate_speech", return_value=(b"data", None)),
            patch("anki_short_story.tts.save_tts_audio", mock_save),
            patch("anki_short_story.tts.cleanup_tts_files"),
            patch("anki_short_story.tts.get_audio_mime_type", return_value="audio/mpeg"),
            patch("anki_short_story.story_dialog_commands._get_tts_temp_dir", return_value="/tmp"),
        ):
            _handle_tts_play("text", MagicMock())

        mock_save.assert_called_once()
        assert mock_save.call_args[0][2] == "Rachel"

    def test_gemini_saves_as_wav(self):
        from anki_short_story.story_dialog_commands import _handle_tts_play

        self._mw.addonManager.getConfig.return_value = {
            "tts": {
                "provider": "gemini",
                "gemini": {"voice": "Kore", "api_key": "key", "model": "gemini-2.5-flash"},
            }
        }
        mock_save = MagicMock(return_value="/tmp/a.wav")

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.tts.generate_speech", return_value=(b"data", None)),
            patch("anki_short_story.tts.save_tts_audio", mock_save),
            patch("anki_short_story.tts.cleanup_tts_files"),
            patch("anki_short_story.tts.get_audio_mime_type", return_value="audio/wav"),
            patch("anki_short_story.story_dialog_commands._get_tts_temp_dir", return_value="/tmp"),
        ):
            _handle_tts_play("text", MagicMock())

        mock_save.assert_called_once()
        assert mock_save.call_args[1]["is_wav"] is True

    def test_error_calls_on_tts_error(self):
        from anki_short_story.story_dialog_commands import _handle_tts_play

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.tts.generate_speech", return_value=(None, "TTS failed")),
        ):
            _handle_tts_play("text", eval_fn)

        joined = " ".join(eval_calls)
        assert "onTTSError(" in joined

    def test_none_audio_no_error_uses_default_message(self):
        from anki_short_story.story_dialog_commands import _handle_tts_play

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
            patch("anki_short_story.tts.generate_speech", return_value=(None, None)),
        ):
            _handle_tts_play("text", eval_fn)

        joined = " ".join(eval_calls)
        assert "onTTSError(" in joined
        assert "No audio" in joined


class TestHandleTtsDownload:
    """Test _handle_tts_download directly (no background thread)."""

    def test_file_not_found_calls_on_tts_error(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with patch("os.path.isfile", return_value=False):
            _handle_tts_download("/no/such/file.mp3", eval_fn)

        assert any("onTTSError('Audio file not found.')" in c for c in eval_calls)

    def test_user_cancels_dialog_no_copy(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        with (
            patch("os.path.isfile", return_value=True),
            patch("aqt.qt.QFileDialog") as mock_qfd,
            patch("shutil.copy2") as mock_copy,
        ):
            mock_qfd.getSaveFileName.return_value = ("", "")
            _handle_tts_download("/audio.mp3", MagicMock())

        mock_copy.assert_not_called()

    def test_successful_copy(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        with (
            patch("os.path.isfile", return_value=True),
            patch("aqt.qt.QFileDialog") as mock_qfd,
            patch("shutil.copy2") as mock_copy,
        ):
            mock_qfd.getSaveFileName.return_value = ("/out.mp3", "")
            _handle_tts_download("/audio.mp3", MagicMock())

        mock_copy.assert_called_once_with("/audio.mp3", "/out.mp3")

    def test_os_error_on_copy_calls_on_tts_error(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        with (
            patch("os.path.isfile", return_value=True),
            patch("aqt.qt.QFileDialog") as mock_qfd,
            patch("shutil.copy2", side_effect=OSError("disk full")),
        ):
            mock_qfd.getSaveFileName.return_value = ("/out.mp3", "")
            _handle_tts_download("/audio.mp3", eval_fn)

        joined = " ".join(eval_calls)
        assert "onTTSError(" in joined
        assert "Save failed" in joined


class TestOpenBrowserAndSettings:
    """Test open_browser and _handle_open_settings."""

    def test_open_browser_calls_browser_show(self):
        from anki_short_story.story_dialog_commands import open_browser

        mock_browser_instance = MagicMock()
        sys.modules["aqt.browser"].Browser = MagicMock(return_value=mock_browser_instance)

        open_browser(12345)

        sys.modules["aqt.browser"].Browser.assert_called_once()
        mock_browser_instance.show.assert_called_once()

    def test_handle_open_settings_instantiates_and_executes(self):
        from anki_short_story.story_dialog_commands import _handle_open_settings

        with patch("anki_short_story.settings.SettingsDialog") as mock_dialog_cls:
            _handle_open_settings()

        mock_dialog_cls.assert_called_once()
        mock_dialog_cls.return_value.exec.assert_called_once()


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

    def test_toggle_view_mode_dispatches(self):
        """toggle_view_mode command is recognized and dispatched."""
        eval_fn = MagicMock()
        cmd = "toggle_view_mode"

        with patch("anki_short_story.story_dialog_commands._handle_toggle_view_mode") as mock_toggle:
            result = handle_story_command(cmd, eval_fn, deck_id=123)

            assert result is True
            mock_toggle.assert_called_once_with(eval_fn, 123)

    def test_toggle_switches_compact_to_detailed(self):
        """Handler flips card_view_mode from compact to detailed and saves."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "compact"}
        mw.addonManager.writeConfig.reset_mock()

        eval_fn = MagicMock()
        _handle_toggle_view_mode(eval_fn, deck_id=1)

        # Verify config was saved with flipped value
        mw.addonManager.writeConfig.assert_called_once()
        saved_config = mw.addonManager.writeConfig.call_args[0][1]
        assert saved_config["card_view_mode"] == "detailed"

    def test_toggle_switches_detailed_to_compact(self):
        """Handler flips card_view_mode from detailed to compact and saves."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "detailed"}
        mw.addonManager.writeConfig.reset_mock()

        eval_fn = MagicMock()
        _handle_toggle_view_mode(eval_fn, deck_id=1)

        mw.addonManager.writeConfig.assert_called_once()
        saved_config = mw.addonManager.writeConfig.call_args[0][1]
        assert saved_config["card_view_mode"] == "compact"

    def test_toggle_calls_eval_fn(self):
        """After toggling, handler calls eval_fn to trigger UI reload."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "compact"}

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731
        _handle_toggle_view_mode(eval_fn, deck_id=1)

        assert len(eval_calls) > 0, "eval_fn should be called to trigger UI update"

    def test_toggle_does_not_reload_page(self):
        """Toggle must not call location.reload() — it destroys UI state."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "compact"}

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731
        _handle_toggle_view_mode(eval_fn, deck_id=1)

        joined = " ".join(eval_calls)
        assert "location.reload" not in joined, "Must not reload page — destroys strategy/days_back state"

    def test_toggle_calls_client_side_swap(self):
        """Toggle calls window._swapViewMode with the new mode."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "compact"}

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731
        _handle_toggle_view_mode(eval_fn, deck_id=1)

        joined = " ".join(eval_calls)
        assert "_swapViewMode" in joined
        assert "detailed" in joined
