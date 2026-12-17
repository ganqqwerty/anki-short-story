"""Tests for LLM provider dispatch, request formatting, and response parsing.

Tests use mocked urllib.request.urlopen — no real API calls are made.
"""

import io
import json
import urllib.error
from unittest.mock import MagicMock, patch

import pytest

from anki_short_story.errors import ErrorCategory
from anki_short_story.llm import (
    _call_anthropic,
    _call_deepseek,
    _call_gemini,
    _call_gigachat,
    _call_grok,
    _call_openai,
    _call_qwen,
    _categorize_http_error,
)


def _mock_response(data: dict):
    """Create a mock urllib response returning JSON data."""
    mock = MagicMock()
    mock.read.return_value = json.dumps(data).encode("utf-8")
    mock.__enter__ = lambda s: s
    mock.__exit__ = MagicMock(return_value=False)
    return mock


def _make_http_error(
    code: int,
    body: bytes = b"",
    headers: dict | None = None,
) -> urllib.error.HTTPError:
    """Create a urllib.error.HTTPError with controllable status code and headers."""
    h = headers or {}
    mock_hdrs = MagicMock()
    mock_hdrs.__contains__ = MagicMock(side_effect=lambda k: k in h)
    mock_hdrs.__getitem__ = MagicMock(side_effect=lambda k: h[k])
    return urllib.error.HTTPError("http://x", code, "test", mock_hdrs, io.BytesIO(body))


# ---------------------------------------------------------------------------
# _categorize_http_error tests
# ---------------------------------------------------------------------------


class TestCategorizeHttpError:

    def test_401_auth_error(self):
        e = _make_http_error(401)
        result = _categorize_http_error("openai", e)
        assert result.category == ErrorCategory.AUTH
        assert result.retryable is False

    def test_429_no_retry_after(self):
        e = _make_http_error(429)
        result = _categorize_http_error("openai", e)
        assert result.category == ErrorCategory.RATE_LIMIT
        assert result.retryable is True

    def test_429_with_retry_after_includes_seconds(self):
        e = _make_http_error(429, headers={"Retry-After": "30"})
        result = _categorize_http_error("openai", e)
        assert "30 seconds" in result.user_message

    def test_429_non_integer_retry_after_ignored(self):
        e = _make_http_error(429, headers={"Retry-After": "soon"})
        result = _categorize_http_error("openai", e)
        assert "30 seconds" not in result.user_message

    def test_400_returns_provider_error(self):
        e = _make_http_error(400, body=b"bad request")
        result = _categorize_http_error("openai", e)
        assert result.category == ErrorCategory.PROVIDER
        assert result.http_status == 400
        assert "bad request" in result.user_message

    def test_403_returns_provider_error(self):
        e = _make_http_error(403)
        result = _categorize_http_error("openai", e)
        assert result.category == ErrorCategory.PROVIDER

    def test_500_returns_server_error(self):
        e = _make_http_error(500)
        result = _categorize_http_error("openai", e)
        assert result.category == ErrorCategory.PROVIDER
        assert result.http_status == 500

    def test_unknown_code_returns_unknown(self):
        # 601 is outside all handled ranges (401, 429, 400-499, 500-599)
        e = _make_http_error(601, body=b"full unknown body")
        result = _categorize_http_error("openai", e)
        assert result.category == ErrorCategory.UNKNOWN
        assert "full unknown body" in result.debug_message

    def test_body_read_exception_does_not_raise(self):
        # fp=None causes e.read() to fail; the try/except in the code handles it
        e = urllib.error.HTTPError("http://x", 400, "test", MagicMock(), None)
        result = _categorize_http_error("openai", e)
        assert result is not None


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
        content, error, truncated = _call_gemini("Write a story", config)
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
    def test_api_key_in_header_only(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({
            "candidates": [{"content": {"parts": [{"text": "ok"}]}}]
        })
        config = {"api_key": "my-secret-key", "model": "gemini-2.0-flash", "max_tokens": 100}
        _call_gemini("hi", config)

        req = mock_urlopen.call_args[0][0]
        assert "my-secret-key" not in req.full_url
        assert req.get_header("X-goog-api-key") == "my-secret-key"

    @patch("urllib.request.urlopen")
    def test_returns_none_on_network_error(self, mock_urlopen):
        import urllib.error
        mock_urlopen.side_effect = urllib.error.URLError("connection refused")
        config = {"api_key": "k", "model": "gemini-2.0-flash", "max_tokens": 100}
        content, error, truncated = _call_gemini("hi", config)
        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_returns_none_on_empty_candidates(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({"candidates": []})
        config = {"api_key": "k", "model": "gemini-2.0-flash", "max_tokens": 100}
        content, error, truncated = _call_gemini("hi", config)
        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_timeout_returns_network_error(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("timed out")
        config = {"api_key": "k", "model": "gemini-2.0-flash", "max_tokens": 100}
        content, error, truncated = _call_gemini("hi", config)
        assert content is None
        assert error is not None
        assert error.category == ErrorCategory.NETWORK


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
        content, error, truncated = _call_anthropic("Write a story", config)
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
        content, error, truncated = _call_anthropic("hi", config)
        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_returns_none_on_empty_content(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({"content": []})
        config = {"api_key": "k", "model": "claude-sonnet-4-5-20250929", "max_tokens": 100}
        content, error, truncated = _call_anthropic("hi", config)
        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_timeout_returns_network_error(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("timed out")
        config = {"api_key": "k", "model": "claude-sonnet-4-5-20250929", "max_tokens": 100}
        content, error, truncated = _call_anthropic("hi", config)
        assert content is None
        assert error is not None
        assert error.category == ErrorCategory.NETWORK

    @patch("urllib.request.urlopen")
    def test_http_401_returns_auth_error(self, mock_urlopen):
        mock_urlopen.side_effect = _make_http_error(401)
        config = {"api_key": "bad", "model": "claude-sonnet-4-5-20250929", "max_tokens": 100}
        content, error, truncated = _call_anthropic("hi", config)
        assert content is None
        assert error.category == ErrorCategory.AUTH

    @patch("urllib.request.urlopen")
    def test_http_429_returns_rate_limit_error(self, mock_urlopen):
        mock_urlopen.side_effect = _make_http_error(429)
        config = {"api_key": "k", "model": "claude-sonnet-4-5-20250929", "max_tokens": 100}
        content, error, truncated = _call_anthropic("hi", config)
        assert content is None
        assert error.category == ErrorCategory.RATE_LIMIT

    @patch("urllib.request.urlopen")
    def test_http_500_returns_server_error(self, mock_urlopen):
        mock_urlopen.side_effect = _make_http_error(500)
        config = {"api_key": "k", "model": "claude-sonnet-4-5-20250929", "max_tokens": 100}
        content, error, truncated = _call_anthropic("hi", config)
        assert content is None
        assert error.category == ErrorCategory.PROVIDER


# ---------------------------------------------------------------------------
# OpenAI IndexError resilience (added with this change)
# ---------------------------------------------------------------------------

class TestCallOpenai:

    @patch("urllib.request.urlopen")
    def test_returns_none_on_empty_choices(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({"choices": []})
        config = {"api_key": "k", "model": "gpt-4o-mini", "max_tokens": 100}
        content, error, truncated = _call_openai("hi", config)
        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_logs_response_length(self, mock_urlopen):
        """Test that debug logging is executed for successful responses."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "Hello world"}}]
        })
        config = {"api_key": "k", "model": "gpt-4o-mini", "max_tokens": 100}

        content, error, truncated = _call_openai("hi", config)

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

    @patch("urllib.request.urlopen")
    def test_gpt5_uses_max_completion_tokens(self, mock_urlopen):
        """OpenAI GPT-5 family should use max_completion_tokens."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "ok"}}]
        })
        config = {"api_key": "k", "model": "gpt-5.4-mini", "max_tokens": 321}

        _call_openai("hi", config)

        req = mock_urlopen.call_args[0][0]
        body = json.loads(req.data.decode("utf-8"))
        assert body["max_completion_tokens"] == 321
        assert "max_tokens" not in body

    @patch("urllib.request.urlopen")
    def test_openai_compatible_base_url_keeps_max_tokens(self, mock_urlopen):
        """Compatible endpoints should keep max_tokens even for GPT-5-like names."""
        mock_urlopen.return_value = _mock_response({
            "choices": [{"message": {"content": "ok"}}]
        })
        config = {"api_key": "k", "model": "gpt-5.4-mini", "max_tokens": 222}

        _call_openai("hi", config, base_url="http://127.0.0.1:8765/v1")

        req = mock_urlopen.call_args[0][0]
        body = json.loads(req.data.decode("utf-8"))
        assert body["max_tokens"] == 222
        assert "max_completion_tokens" not in body

    @patch("urllib.request.urlopen")
    def test_timeout_returns_network_error(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("timed out")
        config = {"api_key": "k", "model": "gpt-4o-mini", "max_tokens": 100}
        content, error, truncated = _call_openai("hi", config)
        assert content is None
        assert error is not None
        assert error.category == ErrorCategory.NETWORK


# ---------------------------------------------------------------------------
# Grok tests (OpenAI-compatible)
# ---------------------------------------------------------------------------

class TestCallGrok:

    @patch("urllib.request.urlopen")
    def test_uses_correct_endpoint(self, mock_urlopen):
        """Verify Grok uses xAI endpoint."""
        mock_urlopen.return_value = _mock_response({
            "output": [{"type": "reasoning"}, {"type": "message", "content": [
                {"type": "output_text", "text": "grok response"}]}],
            "incomplete_details": {"reason": "max_output_tokens"},
        })
        config = {"api_key": "xai-key", "model": "grok-4-1-fast", "max_tokens": 500}
        content, error, truncated = _call_grok("hello", config)

        req = mock_urlopen.call_args[0][0]
        assert req.full_url == "https://api.x.ai/v1/responses"
        assert truncated
        assert content == "grok response"
        assert error is None

    @patch("urllib.request.urlopen")
    def test_request_format(self, mock_urlopen):
        """Verify Grok sends OpenAI-compatible request format."""
        mock_urlopen.return_value = _mock_response({
            "output": [{"type": "message", "content": [{"type": "output_text", "text": "ok"}]}]
        })
        config = {"api_key": "xai-key", "max_tokens": 200}
        messages = [{"role": "user", "content": "test prompt"}]
        assert _call_grok(messages, config) == ("ok", None, False)

        req = mock_urlopen.call_args[0][0]
        body = json.loads(req.data.decode("utf-8"))
        assert body == {"model": "grok-4.7", "max_output_tokens": 200, "input": messages,
                        "store": False, "reasoning": {"effort": "low"}}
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
        content, error, truncated = _call_deepseek("hello", config)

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
        content, error, truncated = _call_qwen("hello", config)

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
        content, error, truncated = _call_gigachat("hello", config)

        assert content == "gigachat response"
        assert error is None
        assert mock_urlopen.call_count == 2

        # Verify OAuth request
        oauth_req = mock_urlopen.call_args_list[0][0][0]
        assert "ngw.devices.sberbank.ru:9443/api/v2/oauth" in oauth_req.full_url
        assert oauth_req.get_header("Authorization") == "Basic client-secret"
        assert oauth_req.get_header("Content-type") == "application/x-www-form-urlencoded"

        # Verify chat request
        chat_req = mock_urlopen.call_args_list[1][0][0]
        assert chat_req.full_url == "https://api.giga.chat/v1/chat/completions"
        assert chat_req.get_header("Authorization") == "Bearer test-token-123"

    @patch("urllib.request.urlopen")
    def test_oauth_failure_returns_none(self, mock_urlopen):
        """Verify that OAuth failure returns None."""
        import urllib.error
        mock_urlopen.side_effect = urllib.error.URLError("OAuth failed")

        config = {"api_key": "bad-secret", "model": "GigaChat", "max_tokens": 500}
        content, error, truncated = _call_gigachat("hello", config)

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
        content, error, truncated = _call_gigachat("hello", config)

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

    @patch("urllib.request.urlopen")
    def test_oauth_http_error_returns_auth_error(self, mock_urlopen):
        mock_urlopen.side_effect = _make_http_error(401)
        config = {"api_key": "bad", "model": "GigaChat", "max_tokens": 500}
        content, error, truncated = _call_gigachat("hello", config)
        assert content is None
        assert error.category == ErrorCategory.AUTH

    @patch("urllib.request.urlopen")
    def test_oauth_missing_access_token_returns_error(self, mock_urlopen):
        mock_urlopen.return_value = _mock_response({})  # no access_token key
        config = {"api_key": "key", "model": "GigaChat", "max_tokens": 500}
        content, error, truncated = _call_gigachat("hello", config)
        assert content is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_chat_http_error_after_successful_oauth(self, mock_urlopen):
        oauth_response = _mock_response({"access_token": "token"})
        mock_urlopen.side_effect = [oauth_response, _make_http_error(429)]
        config = {"api_key": "key", "model": "GigaChat", "max_tokens": 500}
        content, error, truncated = _call_gigachat("hello", config)
        assert content is None
        assert error.category == ErrorCategory.RATE_LIMIT

    @patch("urllib.request.urlopen")
    def test_chat_url_error_returns_network_error(self, mock_urlopen):
        oauth_response = _mock_response({"access_token": "token"})
        mock_urlopen.side_effect = [oauth_response, urllib.error.URLError("network error")]
        config = {"api_key": "key", "model": "GigaChat", "max_tokens": 500}
        content, error, truncated = _call_gigachat("hello", config)
        assert content is None
        assert error.category == ErrorCategory.NETWORK

    @patch("urllib.request.urlopen")
    def test_chat_timeout_returns_network_error(self, mock_urlopen):
        oauth_response = _mock_response({"access_token": "token"})
        mock_urlopen.side_effect = [oauth_response, TimeoutError("timed out")]
        config = {"api_key": "key", "model": "GigaChat", "max_tokens": 500}
        content, error, truncated = _call_gigachat("hello", config)
        assert content is None
        assert error.category == ErrorCategory.NETWORK


# ---------------------------------------------------------------------------
# call_llm_v2 dispatch tests
# ---------------------------------------------------------------------------


class TestCallLlmV2:

    @pytest.mark.parametrize(("provider", "model", "option", "value"), [
        ("openai", "gpt-6-luna", "max_completion_tokens", 123),
        ("local", "local", "max_tokens", 123),
        ("deepseek", "deepseek-flash", "thinking", {"type": "disabled"}),
        ("qwen", "qwen3.7-plus", "enable_thinking", False),
    ])
    def test_missing_model_uses_provider_default(self, provider, model, option, value):
        from anki_short_story.llm import call_llm_v2

        with patch("urllib.request.urlopen", return_value=_mock_response({
            "choices": [{"message": {"content": "story"}}],
        })) as send:
            result = call_llm_v2("hello", {"provider": provider, "max_tokens": 123})
        assert result.content == "story"
        body = json.loads(send.call_args.args[0].data)
        assert body["model"] == model
        assert body[option] == value
        if provider == "local":
            assert "reasoning_effort" not in body

    @pytest.mark.parametrize(("provider", "payload"), [
        ("anthropic", {"content": [{"type": "thinking", "thinking": "private"},
                                   {"type": "text", "text": "a"}, {"type": "text", "text": "b"}]}),
        ("gemini", {"candidates": [{"content": {"parts": [{"thought": True, "text": "private"},
                                                          {"text": "a"}, {"text": "b"}]}}]}),
    ])
    def test_only_visible_text_is_returned(self, provider, payload):
        from anki_short_story.llm import call_llm_v2

        with patch("urllib.request.urlopen", return_value=_mock_response(payload)):
            assert call_llm_v2("hello", {"provider": provider}).content == "ab"

    def test_unsupported_provider_returns_config_error(self):
        from anki_short_story.llm import call_llm_v2

        result = call_llm_v2("hello", {"provider": "nonexistent", "api_key": "k", "model": "m"})
        assert result.content is None
        assert result.error is not None
        assert result.error.category == ErrorCategory.CONFIG


@patch("urllib.request.urlopen")
def test_gemini_keeps_system_instructions_out_of_user_turns(mock_urlopen):
    mock_urlopen.return_value = _mock_response({
        "candidates": [{"content": {"parts": [{"text": "Hallo"}]}}],
    })
    messages = [
        {"role": "system", "content": "Use German"},
        {"role": "user", "content": "Say hello"},
    ]
    _call_gemini(messages, {"model": "gemini-3.8-flash"})
    body = json.loads(mock_urlopen.call_args.args[0].data)
    assert body["systemInstruction"] == {"parts": [{"text": "Use German"}]}
    assert body["contents"] == [{"role": "user", "parts": [{"text": "Say hello"}]}]
