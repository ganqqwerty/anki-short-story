"""Tests for error handling types and factory functions."""

import pytest

from anki_short_story.errors import (
    ErrorCategory,
    ErrorInfo,
    LLMResult,
    auth_error,
    config_error,
    network_error,
    parse_error,
    provider_error,
    rate_limit_error,
)


class TestErrorCategory:
    """Test ErrorCategory enum."""

    def test_has_all_categories(self):
        """Verify all expected error categories exist."""
        assert ErrorCategory.NETWORK.value == "network"
        assert ErrorCategory.AUTH.value == "auth"
        assert ErrorCategory.RATE_LIMIT.value == "rate_limit"
        assert ErrorCategory.PARSE.value == "parse"
        assert ErrorCategory.CONFIG.value == "config"
        assert ErrorCategory.PROVIDER.value == "provider"
        assert ErrorCategory.UNKNOWN.value == "unknown"


class TestErrorInfo:
    """Test ErrorInfo dataclass."""

    def test_creates_basic_error(self):
        """Test creating basic ErrorInfo."""
        error = ErrorInfo(
            category=ErrorCategory.NETWORK,
            user_message="Network error",
            debug_message="Connection failed: timeout",
            retryable=True,
        )

        assert error.category == ErrorCategory.NETWORK
        assert error.user_message == "Network error"
        assert error.debug_message == "Connection failed: timeout"
        assert error.retryable is True
        assert error.http_status is None
        assert error.provider is None
        assert error.original_exception is None

    def test_str_returns_user_message(self):
        """Test __str__ returns user-facing message."""
        error = ErrorInfo(
            category=ErrorCategory.AUTH,
            user_message="Check your API key",
            debug_message="401 Unauthorized",
        )

        assert str(error) == "Check your API key"

    def test_stores_optional_fields(self):
        """Test ErrorInfo stores optional fields."""
        exc = ValueError("test exception")
        error = ErrorInfo(
            category=ErrorCategory.PARSE,
            user_message="Parse failed",
            debug_message="JSON error",
            retryable=True,
            http_status=400,
            provider="openai",
            original_exception=exc,
        )

        assert error.http_status == 400
        assert error.provider == "openai"
        assert error.original_exception is exc


class TestLLMResult:
    """Test LLMResult dataclass."""

    def test_success_result(self):
        """Test successful LLMResult."""
        result = LLMResult(content="Hello world", error=None)

        assert result.content == "Hello world"
        assert result.error is None
        assert result.success is True
        assert bool(result) is True
        assert str(result) == "Hello world"

    def test_error_result(self):
        """Test error LLMResult."""
        error = ErrorInfo(
            category=ErrorCategory.NETWORK,
            user_message="Network error",
            debug_message="Connection timeout",
        )
        result = LLMResult(content=None, error=error)

        assert result.content is None
        assert result.error is error
        assert result.success is False
        assert bool(result) is False
        assert str(result) == ""

    def test_backward_compatibility_truthy(self):
        """Test LLMResult is truthy when content exists (backward compatibility)."""
        result_with_content = LLMResult(content="text", error=None)
        result_without_content = LLMResult(content=None, error=None)

        # Can use in if statements like old `str | None` return
        assert result_with_content
        assert not result_without_content

    def test_backward_compatibility_str(self):
        """Test LLMResult converts to string (backward compatibility)."""
        result = LLMResult(content="Some text", error=None)

        # Can use in string operations like old `str | None` return
        assert str(result) == "Some text"
        assert f"Result: {result}" == "Result: Some text"


class TestNetworkError:
    """Test network_error factory function."""

    def test_creates_network_error_with_default_message(self):
        """Test network_error with default message."""
        exc = TimeoutError("Connection timed out")
        error = network_error("openai", exc)

        assert error.category == ErrorCategory.NETWORK
        assert error.user_message == "Network error calling openai. Check your internet connection."
        assert "openai network error: TimeoutError: Connection timed out" in error.debug_message
        assert error.retryable is True
        assert error.provider == "openai"
        assert error.original_exception is exc

    def test_creates_network_error_with_custom_message(self):
        """Test network_error with custom user message."""
        exc = ConnectionError("DNS lookup failed")
        error = network_error("gemini", exc, "Custom network error")

        assert error.user_message == "Custom network error"
        assert "gemini network error: ConnectionError" in error.debug_message
        assert error.retryable is True


class TestAuthError:
    """Test auth_error factory function."""

    def test_creates_auth_error(self):
        """Test auth_error creation."""
        error = auth_error("openai", http_status=401, details="Invalid API key")

        assert error.category == ErrorCategory.AUTH
        assert error.user_message == "Authentication failed for openai. Check your API key in Settings."
        assert error.debug_message == "openai auth error (HTTP 401): Invalid API key"
        assert error.retryable is False
        assert error.http_status == 401
        assert error.provider == "openai"

    def test_creates_auth_error_without_details(self):
        """Test auth_error without details."""
        error = auth_error("gemini")

        assert error.category == ErrorCategory.AUTH
        assert "gemini" in error.user_message
        assert error.retryable is False


class TestRateLimitError:
    """Test rate_limit_error factory function."""

    def test_creates_rate_limit_error_with_retry_after(self):
        """Test rate_limit_error with retry_after header."""
        error = rate_limit_error("openai", http_status=429, retry_after=60)

        assert error.category == ErrorCategory.RATE_LIMIT
        assert error.user_message == "Rate limit exceeded for openai. Try again in 60 seconds."
        assert error.debug_message == "openai rate limit (HTTP 429)"
        assert error.retryable is True
        assert error.http_status == 429
        assert error.provider == "openai"

    def test_creates_rate_limit_error_without_retry_after(self):
        """Test rate_limit_error without retry_after."""
        error = rate_limit_error("gemini", http_status=429)

        assert error.user_message == "Rate limit exceeded for gemini. Please wait a moment and try again."
        assert error.retryable is True


class TestParseError:
    """Test parse_error factory function."""

    def test_creates_parse_error_with_response_preview(self):
        """Test parse_error with response preview."""
        exc = ValueError("Invalid JSON")
        response = '{"invalid": json syntax here}'
        error = parse_error("openai", exc, response)

        assert error.category == ErrorCategory.PARSE
        assert error.user_message == "Received malformed response from openai. Try again."
        assert "ValueError: Invalid JSON" in error.debug_message
        assert response in error.debug_message
        assert error.retryable is True
        assert error.provider == "openai"
        assert error.original_exception is exc

    def test_creates_parse_error_without_response(self):
        """Test parse_error without response preview."""
        exc = KeyError("missing_key")
        error = parse_error("gemini", exc)

        assert error.category == ErrorCategory.PARSE
        assert "KeyError" in error.debug_message
        assert error.retryable is True

    def test_truncates_long_response_preview(self):
        """Test parse_error truncates long responses to 200 chars."""
        exc = ValueError("test")
        long_response = "x" * 300
        error = parse_error("openai", exc, long_response)

        # Response preview should be truncated to 200 chars
        assert long_response[:200] in error.debug_message
        assert len(error.debug_message) < len(long_response) + 100


class TestConfigError:
    """Test config_error factory function."""

    def test_creates_config_error_with_default_debug_message(self):
        """Test config_error with default debug message."""
        error = config_error("API key not configured")

        assert error.category == ErrorCategory.CONFIG
        assert error.user_message == "API key not configured"
        assert error.debug_message == "API key not configured"
        assert error.retryable is False

    def test_creates_config_error_with_custom_debug_message(self):
        """Test config_error with custom debug message."""
        error = config_error(
            "Invalid template",
            debug_message="Jinja2 syntax error at line 5",
        )

        assert error.user_message == "Invalid template"
        assert error.debug_message == "Jinja2 syntax error at line 5"
        assert error.retryable is False


class TestProviderError:
    """Test provider_error factory function."""

    def test_creates_provider_error(self):
        """Test provider_error creation."""
        error = provider_error("openai", "Model not found", http_status=404)

        assert error.category == ErrorCategory.PROVIDER
        assert error.user_message == "openai error: Model not found"
        assert error.debug_message == "openai provider error (HTTP 404): Model not found"
        assert error.retryable is False
        assert error.http_status == 404
        assert error.provider == "openai"

    def test_creates_provider_error_without_status(self):
        """Test provider_error without HTTP status."""
        error = provider_error("gemini", "Unsupported feature")

        assert error.user_message == "gemini error: Unsupported feature"
        assert error.retryable is False
