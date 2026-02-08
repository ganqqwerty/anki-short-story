"""Tests for LLM-based prompt enhancement."""

from unittest.mock import patch

from anki_short_story.llm import strip_llm_fences
from anki_short_story.prompt_enhancer import (
    enhance_template,
    enhance_tweak,
)

LLM_CONFIG = {"provider": "openai", "api_key": "sk-test", "model": "gpt-4o-mini", "max_tokens": 1000}


class TestStripLlmFences:
    """strip_llm_fences should remove markdown code fences."""

    def test_no_fences(self) -> None:
        assert strip_llm_fences("hello world") == "hello world"

    def test_json_fence(self) -> None:
        text = "```json\n{\"key\": \"value\"}\n```"
        assert strip_llm_fences(text) == '{"key": "value"}'

    def test_plain_fence(self) -> None:
        text = "```\nsome content\n```"
        assert strip_llm_fences(text) == "some content"

    def test_no_closing_fence(self) -> None:
        text = "```jinja2\nsome content"
        assert strip_llm_fences(text) == "some content"

    def test_whitespace_around_fences(self) -> None:
        text = "  \n```\ncontent here\n```\n  "
        assert strip_llm_fences(text) == "content here"


class TestEnhanceTemplate:
    """enhance_template should call LLM and return improved template."""

    @patch("anki_short_story.prompt_enhancer.call_llm")
    def test_success(self, mock_llm) -> None:
        mock_llm.return_value = "Improved template with {{ card.word }}"
        result, error = enhance_template("Original {{ card.word }}", LLM_CONFIG)
        assert result == "Improved template with {{ card.word }}"
        assert error is None
        mock_llm.assert_called_once()

    @patch("anki_short_story.prompt_enhancer.call_llm")
    def test_strips_fences(self, mock_llm) -> None:
        mock_llm.return_value = "```jinja2\nImproved template\n```"
        result, error = enhance_template("Original", LLM_CONFIG)
        assert result == "Improved template"
        assert error is None

    @patch("anki_short_story.prompt_enhancer.call_llm")
    def test_llm_failure(self, mock_llm) -> None:
        mock_llm.return_value = None
        result, error = enhance_template("Original", LLM_CONFIG)
        assert result is None
        assert error is not None
        assert "LLM call failed" in error


class TestEnhanceTweak:
    """enhance_tweak should call LLM and return improved tweak prompt."""

    @patch("anki_short_story.prompt_enhancer.call_llm")
    def test_success(self, mock_llm) -> None:
        mock_llm.return_value = "Better tweak instruction"
        result, error = enhance_tweak("Make it shorter", LLM_CONFIG)
        assert result == "Better tweak instruction"
        assert error is None
        mock_llm.assert_called_once()

    @patch("anki_short_story.prompt_enhancer.call_llm")
    def test_llm_failure(self, mock_llm) -> None:
        mock_llm.return_value = None
        result, error = enhance_tweak("Make it shorter", LLM_CONFIG)
        assert result is None
        assert "LLM call failed" in error
