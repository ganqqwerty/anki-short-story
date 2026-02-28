"""Tests for settings/commands.py _dispatch_op.

These tests verify that the commands module correctly translates between the
pure-layer return values (tuples) and the JSON-serialisable dicts the
frontend expects.  The previous lack of such tests allowed the
suggest_tweak bug to go unnoticed: suggest_tweak() returns a 3-tuple
but the module was returning it raw instead of converting to a dict.
"""

import sys
from unittest.mock import patch

import pytest

from anki_short_story.settings.commands import _dispatch_op

_NO_PROGRESS = lambda pct, msg: None  # noqa: E731


class TestDispatchSuggestTweak:
    """_dispatch_op("suggest_tweak") must return {"label": ..., "prompt": ...}."""

    @patch("anki_short_story.prompt_enhancer.suggest_tweak")
    def test_returns_dict_not_tuple(self, mock_suggest) -> None:
        mock_suggest.return_value = ("Noir style", "Rewrite as film noir", None)
        result = _dispatch_op(
            "suggest_tweak",
            {"existing_labels": ["Shorter"], "llm_config": {"provider": "openai"}},
            _NO_PROGRESS,
        )
        assert result == {"label": "Noir style", "prompt": "Rewrite as film noir"}

    @patch("anki_short_story.prompt_enhancer.suggest_tweak")
    def test_error_raises_runtime_error(self, mock_suggest) -> None:
        mock_suggest.return_value = (None, None, "API key invalid")
        with pytest.raises(RuntimeError, match="API key invalid"):
            _dispatch_op(
                "suggest_tweak",
                {"existing_labels": [], "llm_config": {}},
                _NO_PROGRESS,
            )

    @patch("anki_short_story.prompt_enhancer.suggest_tweak")
    def test_passes_existing_labels_and_llm_config(self, mock_suggest) -> None:
        mock_suggest.return_value = ("Sci-fi", "Set in space", None)
        llm_config = {"provider": "openai", "api_key": "sk-x", "model": "gpt-4o-mini"}
        _dispatch_op(
            "suggest_tweak",
            {"existing_labels": ["Shorter", "Funnier"], "llm_config": llm_config},
            _NO_PROGRESS,
        )
        mock_suggest.assert_called_once_with(["Shorter", "Funnier"], llm_config)


class TestDispatchFetchVoices:
    """_dispatch_op("fetch_voices") must return a plain list, not a wrapped tuple."""

    @patch("anki_short_story.tts.list_voices")
    def test_returns_voice_list(self, mock_list) -> None:
        voices = [{"id": "alloy", "name": "Alloy"}, {"id": "echo", "name": "Echo"}]
        mock_list.return_value = (voices, None)
        result = _dispatch_op(
            "fetch_voices",
            {"provider": "openai", "api_key": "sk-test"},
            _NO_PROGRESS,
        )
        assert result == voices

    @patch("anki_short_story.tts.list_voices")
    def test_error_raises_runtime_error(self, mock_list) -> None:
        mock_list.return_value = (None, "Invalid API key")
        with pytest.raises(RuntimeError, match="Invalid API key"):
            _dispatch_op(
                "fetch_voices",
                {"provider": "elevenlabs", "api_key": "bad-key"},
                _NO_PROGRESS,
            )

    @patch("anki_short_story.tts.list_voices")
    def test_passes_provider_config_dict(self, mock_list) -> None:
        mock_list.return_value = ([], None)
        _dispatch_op(
            "fetch_voices",
            {"provider": "elevenlabs", "api_key": "el-key"},
            _NO_PROGRESS,
        )
        mock_list.assert_called_once_with("elevenlabs", {"api_key": "el-key"})


# ---------------------------------------------------------------------------
# test_voice tests
# ---------------------------------------------------------------------------


class TestDispatchTestVoice:
    """Test _dispatch_op("test_voice") — covers _op_test_voice."""

    def setup_method(self):
        mw = sys.modules["aqt"].mw
        mw.pm.profileFolder.return_value = "/tmp/profile"

    def test_openai_success_returns_played_true(self):
        with (
            patch("anki_short_story.tts.generate_speech", return_value=(b"audio", None)),
            patch("anki_short_story.tts.save_tts_audio", return_value="/tmp/out.mp3"),
            patch("aqt.sound.av_player.play_file"),
        ):
            result = _dispatch_op(
                "test_voice",
                {"provider": "openai", "api_key": "sk", "model": "m", "voice": "alloy"},
                _NO_PROGRESS,
            )

        assert result == {"played": True}

    def test_elevenlabs_uses_voice_id_in_config(self):
        captured: dict = {}

        def fake_generate(text, tts_config):
            captured["tts_config"] = tts_config
            return b"data", None

        with (
            patch("anki_short_story.tts.generate_speech", fake_generate),
            patch("anki_short_story.tts.save_tts_audio", return_value="/tmp/a.mp3"),
            patch("aqt.sound.av_player.play_file"),
        ):
            _dispatch_op(
                "test_voice",
                {"provider": "elevenlabs", "api_key": "key", "model": "", "voice": "v123"},
                _NO_PROGRESS,
            )

        assert captured["tts_config"]["elevenlabs"]["voice_id"] == "v123"

    def test_gemini_saves_as_wav(self):
        captured: dict = {}

        def fake_save(audio_bytes, temp_dir, voice_name, is_wav=False):
            captured["is_wav"] = is_wav
            return "/tmp/a.wav"

        with (
            patch("anki_short_story.tts.generate_speech", return_value=(b"data", None)),
            patch("anki_short_story.tts.save_tts_audio", fake_save),
            patch("aqt.sound.av_player.play_file"),
        ):
            _dispatch_op(
                "test_voice",
                {"provider": "gemini", "api_key": "key", "model": "gemini", "voice": "Kore"},
                _NO_PROGRESS,
            )

        assert captured["is_wav"] is True

    def test_generate_speech_error_raises_runtime_error(self):
        with (
            patch("anki_short_story.tts.generate_speech", return_value=(None, "fail")),
        ):
            with pytest.raises(RuntimeError, match="fail"):
                _dispatch_op(
                    "test_voice",
                    {"provider": "openai", "api_key": "key", "model": "m", "voice": "v"},
                    _NO_PROGRESS,
                )


# ---------------------------------------------------------------------------
# auto_map_field tests
# ---------------------------------------------------------------------------


class TestDispatchAutoMapField:
    """Test _dispatch_op("auto_map_field") — covers _op_auto_map_field."""

    def setup_method(self):
        mw = sys.modules["aqt"].mw
        mw.col = type("Col", (), {})()  # simple object acting as collection

    def test_success_with_mapping(self):
        from anki_short_story.settings.auto_mapping.types import (
            AutoMappingResult,
            FieldMapping,
        )

        mapping = FieldMapping(target_word="Word", definition="Def", target_sentence="Sent")
        result_obj = AutoMappingResult(
            model_id=1, model_name="Basic", mapping=mapping, not_language=False, error=None
        )

        with patch("anki_short_story.settings.auto_mapping.auto_map_note_type", return_value=result_obj):
            result = _dispatch_op(
                "auto_map_field",
                {"model_id": 1, "llm_config": {"provider": "openai"}},
                _NO_PROGRESS,
            )

        assert result["mapping"]["target_word"] == "Word"
        assert result["mapping"]["definition"] == "Def"
        assert result["mapping"]["target_sentence"] == "Sent"

    def test_not_language_returns_none_mapping(self):
        from anki_short_story.settings.auto_mapping.types import AutoMappingResult

        result_obj = AutoMappingResult(
            model_id=1, model_name="NotLang", mapping=None, not_language=True, error=None
        )

        with patch("anki_short_story.settings.auto_mapping.auto_map_note_type", return_value=result_obj):
            result = _dispatch_op(
                "auto_map_field",
                {"model_id": 1, "llm_config": {}},
                _NO_PROGRESS,
            )

        assert result["mapping"] is None
        assert result["not_language"] is True

    def test_error_returns_error_string(self):
        from anki_short_story.settings.auto_mapping.types import AutoMappingResult

        result_obj = AutoMappingResult(
            model_id=1, model_name="Err", mapping=None, not_language=False, error="timeout"
        )

        with patch("anki_short_story.settings.auto_mapping.auto_map_note_type", return_value=result_obj):
            result = _dispatch_op(
                "auto_map_field",
                {"model_id": 1, "llm_config": {}},
                _NO_PROGRESS,
            )

        assert result["error"] == "timeout"


# ---------------------------------------------------------------------------
# open_log_folder tests
# ---------------------------------------------------------------------------


class TestDispatchOpenLogFolder:
    """Test _dispatch_op("open_log_folder") — covers _op_open_log_folder."""

    def test_empty_addon_dir_does_not_call_popen(self):
        with patch("subprocess.Popen") as mock_popen:
            result = _dispatch_op(
                "open_log_folder",
                {"addon_dir": ""},
                _NO_PROGRESS,
            )

        mock_popen.assert_not_called()
        assert result == {}

    def test_non_empty_addon_dir_calls_open(self):
        with patch("subprocess.Popen") as mock_popen:
            result = _dispatch_op(
                "open_log_folder",
                {"addon_dir": "/path/to/addon"},
                _NO_PROGRESS,
            )

        mock_popen.assert_called_once_with(["open", "/path/to/addon"])
        assert result == {}
