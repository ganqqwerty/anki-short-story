"""Tests for settings/commands.py _dispatch_op.

These tests verify that the commands module correctly translates between the
pure-layer return values (tuples) and the JSON-serialisable dicts the
frontend expects.  The previous lack of such tests allowed the
suggest_tweak bug to go unnoticed: suggest_tweak() returns a 3-tuple
but the module was returning it raw instead of converting to a dict.
"""

from unittest.mock import MagicMock, patch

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
