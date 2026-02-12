"""Tests for LLM-based prompt enhancement."""

from unittest.mock import patch

from anki_short_story.errors import LLMResult, auth_error
from anki_short_story.llm import strip_llm_fences
from anki_short_story.prompt_enhancer import (
    enhance_template,
    suggest_tweak,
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

    @patch("anki_short_story.prompt_enhancer.call_llm_v2")
    def test_success(self, mock_llm) -> None:
        mock_llm.return_value = LLMResult(content="Improved template with {{ card.word }}")
        result, error = enhance_template("Original {{ card.word }}", LLM_CONFIG)
        assert result == "Improved template with {{ card.word }}"
        assert error is None
        mock_llm.assert_called_once()

    @patch("anki_short_story.prompt_enhancer.call_llm_v2")
    def test_strips_fences(self, mock_llm) -> None:
        mock_llm.return_value = LLMResult(content="```jinja2\nImproved template\n```")
        result, error = enhance_template("Original", LLM_CONFIG)
        assert result == "Improved template"
        assert error is None

    @patch("anki_short_story.prompt_enhancer.call_llm_v2")
    def test_llm_failure(self, mock_llm) -> None:
        mock_llm.return_value = LLMResult(content=None, error=auth_error("openai", 401))
        result, error = enhance_template("Original", LLM_CONFIG)
        assert result is None
        assert error is not None
        assert "API key" in error


class TestSuggestTweak:
    """suggest_tweak should call LLM and return a new tweak idea."""

    @patch("anki_short_story.prompt_enhancer.call_llm_v2")
    def test_success(self, mock_llm) -> None:
        mock_llm.return_value = LLMResult(content="LABEL: Noir style\nPROMPT: Rewrite as a film noir narrative")
        label, prompt, error = suggest_tweak(["Shorter story"], LLM_CONFIG)
        assert label == "Noir style"
        assert prompt == "Rewrite as a film noir narrative"
        assert error is None
        mock_llm.assert_called_once()

    @patch("anki_short_story.prompt_enhancer.call_llm_v2")
    def test_llm_failure(self, mock_llm) -> None:
        mock_llm.return_value = LLMResult(content=None, error=auth_error("openai", 401))
        label, prompt, error = suggest_tweak(["Shorter story"], LLM_CONFIG)
        assert label is None
        assert prompt is None
        assert error is not None
        assert "API key" in error

    @patch("anki_short_story.prompt_enhancer.call_llm_v2")
    def test_unparseable_response(self, mock_llm) -> None:
        mock_llm.return_value = LLMResult(content="Here is a random response with no structure")
        label, prompt, error = suggest_tweak([], LLM_CONFIG)
        assert label is None
        assert prompt is None
        assert error is not None
        assert "parse" in error.lower()

    @patch("anki_short_story.prompt_enhancer.call_llm_v2")
    def test_existing_tweaks_passed_in_prompt(self, mock_llm) -> None:
        mock_llm.return_value = LLMResult(content="LABEL: Time travel\nPROMPT: Set the story in the future")
        suggest_tweak(["Shorter story", "Easier story"], LLM_CONFIG)
        call_args = mock_llm.call_args[0][0]
        assert "Shorter story" in call_args
        assert "Easier story" in call_args
