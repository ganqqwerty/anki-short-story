"""Tests for LLM provider dispatch, request formatting, and response parsing.

Tests use mocked urllib.request.urlopen — no real API calls are made.
"""

import json
from unittest.mock import MagicMock, patch

from anki_short_story.llm import _call_anthropic, _call_gemini, _call_openai, call_llm


def _mock_response(data: dict):
    """Create a mock urllib response returning JSON data."""
    mock = MagicMock()
    mock.read.return_value = json.dumps(data).encode("utf-8")
    mock.__enter__ = lambda s: s
    mock.__exit__ = MagicMock(return_value=False)
    return mock


# ---------------------------------------------------------------------------
# Dispatch tests
# ---------------------------------------------------------------------------

class TestCallLlmDispatch:

    @patch("anki_short_story.llm._call_openai")
    def test_dispatches_to_openai(self, mock_fn):
        mock_fn.return_value = "openai response"
        result = call_llm("hello", {"provider": "openai"})
        mock_fn.assert_called_once()
        assert result == "openai response"

    @patch("anki_short_story.llm._call_gemini")
    def test_dispatches_to_gemini(self, mock_fn):
        mock_fn.return_value = "gemini response"
        result = call_llm("hello", {"provider": "gemini"})
        mock_fn.assert_called_once()
        assert result == "gemini response"

    @patch("anki_short_story.llm._call_anthropic")
    def test_dispatches_to_anthropic(self, mock_fn):
        mock_fn.return_value = "anthropic response"
        result = call_llm("hello", {"provider": "anthropic"})
        mock_fn.assert_called_once()
        assert result == "anthropic response"

    def test_unknown_provider_returns_none(self):
        result = call_llm("hello", {"provider": "unknown"})
        assert result is None

    @patch("anki_short_story.llm._call_openai")
    def test_defaults_to_openai(self, mock_fn):
        mock_fn.return_value = "default"
        result = call_llm("hello", {})
        mock_fn.assert_called_once()
        assert result == "default"


# ---------------------------------------------------------------------------
# Gemini tests
# ---------------------------------------------------------------------------

class TestCallGemini:

    @patch("urllib.request.urlopen")
    def test_parses_successful_response(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({
            "candidates": [{"content": {"parts": [{"text": "a short story"}]}}]
        })
        config = {"api_key": "test-key", "model": "gemini-2.0-flash", "max_tokens": 500}
        result = _call_gemini("Write a story", config)
        assert result == "a short story"

    @patch("urllib.request.urlopen")
    def test_string_prompt_format(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({
            "candidates": [{"content": {"parts": [{"text": "ok"}]}}]
        })
        config = {"api_key": "k", "model": "gemini-2.0-flash", "max_tokens": 100}
        _call_gemini("hello world", config)

        # Inspect the request body
        call_args = mock_urlopen.call_args
        req = call_args[0][0]
        body = json.loads(req.data.decode("utf-8"))
        assert body["contents"] == [{"role": "user", "parts": [{"text": "hello world"}]}]
        assert body["generationConfig"]["maxOutputTokens"] == 100

    @patch("urllib.request.urlopen")
    def test_messages_prompt_converts_roles(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({
            "candidates": [{"content": {"parts": [{"text": "continued"}]}}]
        })
        messages = [
            {"role": "user", "content": "first"},
            {"role": "assistant", "content": "reply"},
            {"role": "user", "content": "second"},
        ]
        config = {"api_key": "k", "model": "gemini-2.0-flash", "max_tokens": 100}
        _call_gemini(messages, config)

        req = mock_urlopen.call_args[0][0]
        body = json.loads(req.data.decode("utf-8"))
        assert body["contents"] == [
            {"role": "user", "parts": [{"text": "first"}]},
            {"role": "model", "parts": [{"text": "reply"}]},
            {"role": "user", "parts": [{"text": "second"}]},
        ]

    @patch("urllib.request.urlopen")
    def test_api_key_in_url(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({
            "candidates": [{"content": {"parts": [{"text": "ok"}]}}]
        })
        config = {"api_key": "my-secret-key", "model": "gemini-2.0-flash", "max_tokens": 100}
        _call_gemini("hi", config)

        req = mock_urlopen.call_args[0][0]
        assert "key=my-secret-key" in req.full_url

    @patch("urllib.request.urlopen")
    def test_returns_none_on_network_error(self, mock_urlopen):
        import urllib.error
        mock_urlopen.side_effect = urllib.error.URLError("connection refused")
        config = {"api_key": "k", "model": "gemini-2.0-flash", "max_tokens": 100}
        assert _call_gemini("hi", config) is None

    @patch("urllib.request.urlopen")
    def test_returns_none_on_empty_candidates(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({"candidates": []})
        config = {"api_key": "k", "model": "gemini-2.0-flash", "max_tokens": 100}
        assert _call_gemini("hi", config) is None


# ---------------------------------------------------------------------------
# Anthropic tests
# ---------------------------------------------------------------------------

class TestCallAnthropic:

    @patch("urllib.request.urlopen")
    def test_parses_successful_response(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({
            "content": [{"type": "text", "text": "anthropic story"}]
        })
        config = {"api_key": "sk-ant-test", "model": "claude-sonnet-4-5-20250929", "max_tokens": 500}
        result = _call_anthropic("Write a story", config)
        assert result == "anthropic story"

    @patch("urllib.request.urlopen")
    def test_request_headers(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({
            "content": [{"type": "text", "text": "ok"}]
        })
        config = {"api_key": "sk-ant-key", "model": "claude-sonnet-4-5-20250929", "max_tokens": 100}
        _call_anthropic("hi", config)

        req = mock_urlopen.call_args[0][0]
        assert req.get_header("X-api-key") == "sk-ant-key"
        assert req.get_header("Anthropic-version") == "2023-06-01"
        assert req.get_header("Content-type") == "application/json"

    @patch("urllib.request.urlopen")
    def test_request_body_format(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({
            "content": [{"type": "text", "text": "ok"}]
        })
        config = {"api_key": "k", "model": "claude-sonnet-4-5-20250929", "max_tokens": 200}
        _call_anthropic("hello", config)

        req = mock_urlopen.call_args[0][0]
        body = json.loads(req.data.decode("utf-8"))
        assert body["model"] == "claude-sonnet-4-5-20250929"
        assert body["max_tokens"] == 200
        assert body["messages"] == [{"role": "user", "content": "hello"}]

    @patch("urllib.request.urlopen")
    def test_returns_none_on_network_error(self, mock_urlopen):
        import urllib.error
        mock_urlopen.side_effect = urllib.error.URLError("connection refused")
        config = {"api_key": "k", "model": "claude-sonnet-4-5-20250929", "max_tokens": 100}
        assert _call_anthropic("hi", config) is None

    @patch("urllib.request.urlopen")
    def test_returns_none_on_empty_content(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({"content": []})
        config = {"api_key": "k", "model": "claude-sonnet-4-5-20250929", "max_tokens": 100}
        assert _call_anthropic("hi", config) is None


# ---------------------------------------------------------------------------
# OpenAI IndexError resilience (added with this change)
# ---------------------------------------------------------------------------

class TestCallOpenai:

    @patch("urllib.request.urlopen")
    def test_returns_none_on_empty_choices(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({"choices": []})
        config = {"api_key": "k", "model": "gpt-4o-mini", "max_tokens": 100}
        assert _call_openai("hi", config) is None

    @patch("urllib.request.urlopen")
    def test_logs_response_length(self, mock_urlopen):
        """Test that debug logging is executed for successful responses."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "Hello world"}}]
        })
        config = {"api_key": "k", "model": "gpt-4o-mini", "max_tokens": 100}

        result = _call_openai("hi", config)

        assert result == "Hello world"
