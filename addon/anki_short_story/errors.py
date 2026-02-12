"""Structured error types for LLM and service operations.

This module provides a standardized way to represent and categorize errors
throughout the add-on, with separation between user-facing messages and
debug details.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Union


class ErrorCategory(Enum):
    """Categories of errors that can occur in LLM operations."""

    # Network-related errors (retryable)
    NETWORK = "network"  # Connection failed, timeout

    # Authentication/authorization errors (not retryable without user action)
    AUTH = "auth"  # Invalid API key, insufficient permissions

    # Rate limiting (retryable after delay)
    RATE_LIMIT = "rate_limit"  # Too many requests, quota exceeded

    # API response errors (may be retryable)
    PARSE = "parse"  # Malformed JSON, unexpected response structure

    # Configuration errors (not retryable without user action)
    CONFIG = "config"  # Missing API key, invalid model, invalid template

    # Provider-specific errors
    PROVIDER = "provider"  # Model not found, unsupported feature

    # Unknown/unexpected errors
    UNKNOWN = "unknown"


@dataclass
class ErrorInfo:
    """Structured error information with user-facing and debug details.

    Attributes:
        category: The error category (for programmatic handling)
        user_message: Short, friendly message for the user (no technical details)
        debug_message: Technical details for logging (exception, stack trace, etc.)
        retryable: Whether the operation can be retried
        http_status: HTTP status code if applicable (None otherwise)
        provider: LLM provider name if applicable (e.g., "openai", "gemini")
        original_exception: The original exception that caused the error (if any)
    """

    category: ErrorCategory
    user_message: str
    debug_message: str
    retryable: bool = False
    http_status: Union[int, None] = None
    provider: Union[str, None] = None
    original_exception: Union[Exception, None] = None

    def __str__(self) -> str:
        """Return user-facing message for display."""
        return self.user_message


@dataclass
class LLMResult:
    """Result of an LLM operation (backward-compatible with str | None).

    This allows gradual migration:
    - Old code: `result = call_llm(...); if result: ...`
    - New code: `result = call_llm(...); if result.error: ...`
    """

    content: Union[str, None]
    error: Union[ErrorInfo, None] = None

    def __bool__(self) -> bool:
        """Truthy if content exists (backward compatibility)."""
        return self.content is not None

    def __str__(self) -> str:
        """Return content (backward compatibility)."""
        return self.content or ""

    @property
    def success(self) -> bool:
        """True if operation succeeded."""
        return self.error is None and self.content is not None


# Error factory functions for common cases


def network_error(
    provider: str,
    exception: Exception,
    user_message: Union[str, None] = None,
) -> ErrorInfo:
    """Create a network error."""
    default_message = (
        f"Network error calling {provider}. Check your internet connection."
    )
    return ErrorInfo(
        category=ErrorCategory.NETWORK,
        user_message=user_message or default_message,
        debug_message=f"{provider} network error: {type(exception).__name__}: {exception}",
        retryable=True,
        provider=provider,
        original_exception=exception,
    )


def auth_error(
    provider: str,
    http_status: Union[int, None] = None,
    details: str = "",
) -> ErrorInfo:
    """Create an authentication error."""
    return ErrorInfo(
        category=ErrorCategory.AUTH,
        user_message=f"Authentication failed for {provider}. Check your API key in Settings.",
        debug_message=f"{provider} auth error (HTTP {http_status}): {details}",
        retryable=False,
        http_status=http_status,
        provider=provider,
    )


def rate_limit_error(
    provider: str,
    http_status: Union[int, None] = None,
    retry_after: Union[int, None] = None,
) -> ErrorInfo:
    """Create a rate limit error."""
    msg = f"Rate limit exceeded for {provider}."
    if retry_after:
        msg += f" Try again in {retry_after} seconds."
    else:
        msg += " Please wait a moment and try again."

    return ErrorInfo(
        category=ErrorCategory.RATE_LIMIT,
        user_message=msg,
        debug_message=f"{provider} rate limit (HTTP {http_status})",
        retryable=True,
        http_status=http_status,
        provider=provider,
    )


def parse_error(
    provider: str,
    exception: Exception,
    response_preview: str = "",
) -> ErrorInfo:
    """Create a parse error."""
    preview = response_preview[:200] if response_preview else ""
    return ErrorInfo(
        category=ErrorCategory.PARSE,
        user_message=f"Received malformed response from {provider}. Try again.",
        debug_message=f"{provider} parse error: {type(exception).__name__}: {exception}. Response: {preview}",
        retryable=True,
        provider=provider,
        original_exception=exception,
    )


def config_error(
    message: str,
    debug_message: Union[str, None] = None,
) -> ErrorInfo:
    """Create a configuration error."""
    return ErrorInfo(
        category=ErrorCategory.CONFIG,
        user_message=message,
        debug_message=debug_message or message,
        retryable=False,
    )


def provider_error(
    provider: str,
    message: str,
    http_status: Union[int, None] = None,
) -> ErrorInfo:
    """Create a provider-specific error."""
    return ErrorInfo(
        category=ErrorCategory.PROVIDER,
        user_message=f"{provider} error: {message}",
        debug_message=f"{provider} provider error (HTTP {http_status}): {message}",
        retryable=False,
        http_status=http_status,
        provider=provider,
    )
