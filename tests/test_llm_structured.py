"""Tests for structured-output request formatting in the LLM layer.

Validates that _call_openai correctly includes/omits response_format
when structured output is requested, and that the local provider
forwards the parameter correctly.

All tests use mocked urllib — no real API calls.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from anki_short_story.llm import _call_openai


def _mock_response(data: dict) -> MagicMock:
    """Create a mock urllib response returning JSON data."""
    mock = MagicMock()
    mock.read.return_value = json.dumps(data).encode("utf-8")
    mock.__enter__ = lambda s: s
    mock.__exit__ = MagicMock(return_value=False)
    return mock


_OPENAI_SUCCESS = {
    "choices": [{"message": {"content": "test story"}, "finish_reason": "stop"}]
}

_OPENAI_CONTENT_PARTS = {
    "choices": [
        {
            "message": {
                "content": [
                    {"type": "output_text", "text": "structured "},
                    {"type": "output_text", "text": "story"},
                ]
            },
            "finish_reason": "stop",
        }
    ]
}

_OPENAI_REFUSAL = {
    "choices": [
        {
            "message": {
                "content": None,
                "refusal": "I can't comply with that request.",
            },
            "finish_reason": "stop",
        }
    ]
}


class TestStructuredOutputRequestFormatting:
    """Verify that structured-output config modifies the HTTP request body."""

    @patch("urllib.request.urlopen")
    def test_call_openai_with_structured_output_includes_response_format(
        self, mock_urlopen: MagicMock
    ) -> None:
        """When structured_output schema is provided, request body includes response_format."""
        mock_urlopen.return_value = _mock_response(_OPENAI_SUCCESS)

        schema = {"type": "object", "properties": {"paragraphs": {"type": "array"}}}
        config = {
            "api_key": "sk-test",
            "model": "gpt-4o",
            "max_tokens": 2000,
            "structured_output": {"schema": schema},
        }

        _call_openai("Write a story", config)

        # Extract the request body that was sent
        call_args = mock_urlopen.call_args
        request = call_args[0][0]
        body = json.loads(request.data.decode("utf-8"))

        assert "response_format" in body
        assert body["response_format"]["type"] == "json_schema"
        assert "schema" in body["response_format"]["json_schema"]

    @patch("urllib.request.urlopen")
    def test_call_openai_without_structured_output_no_response_format(
        self, mock_urlopen: MagicMock
    ) -> None:
        """When structured_output is absent, request body has no response_format."""
        mock_urlopen.return_value = _mock_response(_OPENAI_SUCCESS)

        config = {
            "api_key": "sk-test",
            "model": "gpt-4o",
            "max_tokens": 2000,
        }

        _call_openai("Write a story", config)

        call_args = mock_urlopen.call_args
        request = call_args[0][0]
        body = json.loads(request.data.decode("utf-8"))

        assert "response_format" not in body

    @patch("urllib.request.urlopen")
    def test_local_provider_passes_structured_output_to_call_openai(
        self, mock_urlopen: MagicMock
    ) -> None:
        """The local dispatch path forwards structured_output to _call_openai."""
        from anki_short_story.llm import call_llm_v2

        mock_urlopen.return_value = _mock_response(_OPENAI_SUCCESS)

        schema = {"type": "object", "properties": {"paragraphs": {"type": "array"}}}
        config = {
            "provider": "local",
            "api_key": "test-key",
            "model": "test-model",
            "max_tokens": 2000,
            "base_url": "http://127.0.0.1:9999/v1",
            "structured_output": {"schema": schema},
        }

        result = call_llm_v2("Write a story", config)

        call_args = mock_urlopen.call_args
        request = call_args[0][0]
        body = json.loads(request.data.decode("utf-8"))

        assert "response_format" in body

    @patch("urllib.request.urlopen")
    def test_call_openai_accepts_content_part_arrays(
        self, mock_urlopen: MagicMock
    ) -> None:
        """OpenAI-compatible content-part arrays are flattened into text."""
        mock_urlopen.return_value = _mock_response(_OPENAI_CONTENT_PARTS)

        config = {
            "api_key": "sk-test",
            "model": "gpt-4o",
            "max_tokens": 2000,
        }

        content, error, truncated = _call_openai("Write a story", config)

        assert error is None
        assert content == "structured story"
        assert truncated is False

    @patch("urllib.request.urlopen")
    def test_call_openai_returns_user_facing_error_on_refusal(
        self, mock_urlopen: MagicMock
    ) -> None:
        """Model refusals should not flow into downstream JSON parsing as 'None'."""
        mock_urlopen.return_value = _mock_response(_OPENAI_REFUSAL)

        config = {
            "api_key": "sk-test",
            "model": "gpt-4o",
            "max_tokens": 2000,
        }

        content, error, truncated = _call_openai("Write a story", config)

        assert content is None
        assert error is not None
        assert "refused" in error.user_message.lower()
        assert truncated is False
