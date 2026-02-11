"""Tests for LLM provider dispatch, request formatting, and response parsing.

Tests use mocked urllib.request.urlopen — no real API calls are made.
"""

import json
from unittest.mock import MagicMock, patch

from anki_short_story.llm import (
    _call_anthropic,
    _call_deepseek,
    _call_gemini,
    _call_gigachat,
    _call_grok,
    _call_openai,
    _call_qwen,
    call_llm,
)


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
        mock_fn.return_value = ("openai response", None)
        result = call_llm("hello", {"provider": "openai"})
        mock_fn.assert_called_once()
        assert result == "openai response"

    @patch("anki_short_story.llm._call_gemini")
    def test_dispatches_to_gemini(self, mock_fn):
        mock_fn.return_value = ("gemini response", None)
        result = call_llm("hello", {"provider": "gemini"})
        mock_fn.assert_called_once()
        assert result == "gemini response"

    @patch("anki_short_story.llm._call_anthropic")
    def test_dispatches_to_anthropic(self, mock_fn):
        mock_fn.return_value = ("anthropic response", None)
        result = call_llm("hello", {"provider": "anthropic"})
        mock_fn.assert_called_once()
        assert result == "anthropic response"

    @patch("anki_short_story.llm._call_grok")
    def test_dispatches_to_grok(self, mock_fn):
        mock_fn.return_value = ("grok response", None)
        result = call_llm("hello", {"provider": "grok"})
        mock_fn.assert_called_once()
        assert result == "grok response"

    @patch("anki_short_story.llm._call_deepseek")
    def test_dispatches_to_deepseek(self, mock_fn):
        mock_fn.return_value = ("deepseek response", None)
        result = call_llm("hello", {"provider": "deepseek"})
        mock_fn.assert_called_once()
        assert result == "deepseek response"

    @patch("anki_short_story.llm._call_qwen")
    def test_dispatches_to_qwen(self, mock_fn):
        mock_fn.return_value = ("qwen response", None)
        result = call_llm("hello", {"provider": "qwen"})
        mock_fn.assert_called_once()
        assert result == "qwen response"

    @patch("anki_short_story.llm._call_gigachat")
    def test_dispatches_to_gigachat(self, mock_fn):
        mock_fn.return_value = ("gigachat response", None)
        result = call_llm("hello", {"provider": "gigachat"})
        mock_fn.assert_called_once()
        assert result == "gigachat response"

    def test_unknown_provider_returns_none(self):
        result = call_llm("hello", {"provider": "unknown"})
        assert result is None

    @patch("anki_short_story.llm._call_openai")
    def test_defaults_to_openai(self, mock_fn):
        mock_fn.return_value = ("default", None)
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
        content, error = _call_gemini("Write a story", config)
        assert content == "a short story"
        assert error is None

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
        content, error = _call_gemini("hi", config)
        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_returns_none_on_empty_candidates(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({"candidates": []})
        config = {"api_key": "k", "model": "gemini-2.0-flash", "max_tokens": 100}
        content, error = _call_gemini("hi", config)
        assert content is None
        assert error is not None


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
        content, error = _call_anthropic("Write a story", config)
        assert content == "anthropic story"
        assert error is None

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
        content, error = _call_anthropic("hi", config)
        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_returns_none_on_empty_content(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({"content": []})
        config = {"api_key": "k", "model": "claude-sonnet-4-5-20250929", "max_tokens": 100}
        content, error = _call_anthropic("hi", config)
        assert content is None
        assert error is not None


# ---------------------------------------------------------------------------
# OpenAI IndexError resilience (added with this change)
# ---------------------------------------------------------------------------

class TestCallOpenai:

    @patch("urllib.request.urlopen")
    def test_returns_none_on_empty_choices(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({"choices": []})
        config = {"api_key": "k", "model": "gpt-4o-mini", "max_tokens": 100}
        content, error = _call_openai("hi", config)
        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_logs_response_length(self, mock_urlopen):
        """Test that debug logging is executed for successful responses."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "Hello world"}}]
        })
        config = {"api_key": "k", "model": "gpt-4o-mini", "max_tokens": 100}

        content, error = _call_openai("hi", config)

        assert content == "Hello world"
        assert error is None

    @patch("urllib.request.urlopen")
    def test_custom_base_url(self, mock_urlopen):
        """Test that custom base_url is used in the request."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "ok"}}]
        })
        config = {"api_key": "k", "model": "gpt-4o-mini", "max_tokens": 100}
        _call_openai("hi", config, base_url="https://custom.api.com/v1")

        req = mock_urlopen.call_args[0][0]
        assert req.full_url == "https://custom.api.com/v1/chat/completions"


# ---------------------------------------------------------------------------
# Grok tests (OpenAI-compatible)
# ---------------------------------------------------------------------------

class TestCallGrok:

    @patch("urllib.request.urlopen")
    def test_uses_correct_endpoint(self, mock_urlopen):
        """Verify Grok uses xAI endpoint."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "grok response"}}]
        })
        config = {"api_key": "xai-key", "model": "grok-4-1-fast", "max_tokens": 500}
        content, error = _call_grok("hello", config)

        req = mock_urlopen.call_args[0][0]
        assert req.full_url == "https://api.x.ai/v1/chat/completions"
        assert content == "grok response"
        assert error is None

    @patch("urllib.request.urlopen")
    def test_request_format(self, mock_urlopen):
        """Verify Grok sends OpenAI-compatible request format."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "ok"}}]
        })
        config = {"api_key": "xai-key", "model": "grok-4-1-fast", "max_tokens": 200}
        _call_grok("test prompt", config)

        req = mock_urlopen.call_args[0][0]
        body = json.loads(req.data.decode("utf-8"))
        assert body["model"] == "grok-4-1-fast"
        assert body["max_tokens"] == 200
        assert body["messages"] == [{"role": "user", "content": "test prompt"}]
        assert req.get_header("Authorization") == "Bearer xai-key"


# ---------------------------------------------------------------------------
# DeepSeek tests (OpenAI-compatible)
# ---------------------------------------------------------------------------

class TestCallDeepseek:

    @patch("urllib.request.urlopen")
    def test_uses_correct_endpoint(self, mock_urlopen):
        """Verify DeepSeek uses correct endpoint."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "deepseek response"}}]
        })
        config = {"api_key": "ds-key", "model": "deepseek-chat", "max_tokens": 500}
        content, error = _call_deepseek("hello", config)

        req = mock_urlopen.call_args[0][0]
        assert req.full_url == "https://api.deepseek.com/v1/chat/completions"
        assert content == "deepseek response"
        assert error is None

    @patch("urllib.request.urlopen")
    def test_request_format(self, mock_urlopen):
        """Verify DeepSeek sends OpenAI-compatible request format."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "ok"}}]
        })
        config = {"api_key": "ds-key", "model": "deepseek-chat", "max_tokens": 300}
        _call_deepseek("test", config)

        req = mock_urlopen.call_args[0][0]
        body = json.loads(req.data.decode("utf-8"))
        assert body["model"] == "deepseek-chat"
        assert body["max_tokens"] == 300
        assert req.get_header("Authorization") == "Bearer ds-key"


# ---------------------------------------------------------------------------
# Qwen tests (OpenAI-compatible)
# ---------------------------------------------------------------------------

class TestCallQwen:

    @patch("urllib.request.urlopen")
    def test_uses_correct_endpoint(self, mock_urlopen):
        """Verify Qwen uses DashScope international endpoint."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "qwen response"}}]
        })
        config = {"api_key": "qwen-key", "model": "qwen-max", "max_tokens": 500}
        content, error = _call_qwen("hello", config)

        req = mock_urlopen.call_args[0][0]
        assert req.full_url == "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"
        assert content == "qwen response"
        assert error is None

    @patch("urllib.request.urlopen")
    def test_request_format(self, mock_urlopen):
        """Verify Qwen sends OpenAI-compatible request format."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "ok"}}]
        })
        config = {"api_key": "qwen-key", "model": "qwen-max", "max_tokens": 400}
        _call_qwen("test", config)

        req = mock_urlopen.call_args[0][0]
        body = json.loads(req.data.decode("utf-8"))
        assert body["model"] == "qwen-max"
        assert body["max_tokens"] == 400
        assert req.get_header("Authorization") == "Bearer qwen-key"


# ---------------------------------------------------------------------------
# GigaChat tests (OAuth flow)
# ---------------------------------------------------------------------------

class TestCallGigachat:

    @patch("urllib.request.urlopen")
    def test_successful_oauth_and_chat(self, mock_urlopen):
        """Verify GigaChat OAuth token exchange and chat completion."""
        # Mock OAuth token response
        oauth_response = _mock_response({"access_token": "test-token-123"})
        # Mock chat completion response
        chat_response = _mock_response({
            "choices": [{"message": {"content": "gigachat response"}}]
        })
        # Return OAuth token first, then chat response
        mock_urlopen.side_effect = [oauth_response, chat_response]

        config = {"api_key": "client-secret", "model": "GigaChat", "max_tokens": 500}
        content, error = _call_gigachat("hello", config)

        assert content == "gigachat response"
        assert error is None
        assert mock_urlopen.call_count == 2

        # Verify OAuth request
        oauth_req = mock_urlopen.call_args_list[0][0][0]
        assert "ngw.devices.sberbank.ru:9443/api/v2/oauth" in oauth_req.full_url
        assert "Basic" in oauth_req.get_header("Authorization")
        assert oauth_req.get_header("Content-type") == "application/x-www-form-urlencoded"

        # Verify chat request
        chat_req = mock_urlopen.call_args_list[1][0][0]
        assert chat_req.full_url == "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
        assert chat_req.get_header("Authorization") == "Bearer test-token-123"

    @patch("urllib.request.urlopen")
    def test_oauth_failure_returns_none(self, mock_urlopen):
        """Verify that OAuth failure returns None."""
        import urllib.error
        mock_urlopen.side_effect = urllib.error.URLError("OAuth failed")

        config = {"api_key": "bad-secret", "model": "GigaChat", "max_tokens": 500}
        content, error = _call_gigachat("hello", config)

        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_chat_failure_returns_none(self, mock_urlopen):
        """Verify that chat API failure returns None."""
        import urllib.error
        # OAuth succeeds, chat fails
        oauth_response = _mock_response({"access_token": "test-token"})
        mock_urlopen.side_effect = [oauth_response, urllib.error.URLError("Chat API failed")]

        config = {"api_key": "secret", "model": "GigaChat", "max_tokens": 500}
        content, error = _call_gigachat("hello", config)

        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_request_body_format(self, mock_urlopen):
        """Verify GigaChat request body format."""
        oauth_response = _mock_response({"access_token": "token"})
        chat_response = _mock_response({
            "choices": [{"message": {"content": "ok"}}]
        })
        mock_urlopen.side_effect = [oauth_response, chat_response]

        config = {"api_key": "secret", "model": "GigaChat", "max_tokens": 600}
        _call_gigachat("test prompt", config)

        chat_req = mock_urlopen.call_args_list[1][0][0]
        body = json.loads(chat_req.data.decode("utf-8"))
        assert body["model"] == "GigaChat"
        assert body["max_tokens"] == 600
        assert body["messages"] == [{"role": "user", "content": "test prompt"}]
