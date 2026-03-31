"""Stage 2 acceptance tests — provider metadata, config schema, prompt rendering, Gemini.

Tests target Stage 2 implementation:
- Provider `supports_structured_output` flag
- Config schema changes (tooltip_trigger, clickable_words removal)
- Prompt rendering with target_language replacing legacy Language variable
- Gemini structured output request formatting

All tests are expected to FAIL until Stage 2 implementation lands.
"""

from __future__ import annotations

import io
import json
from unittest.mock import MagicMock, patch

import pytest


# ===========================================================================
# 1a. Provider metadata — supports_structured_output
# ===========================================================================


class TestProviderStructuredOutputFlag:
    """Each provider must declare supports_structured_output."""

    @pytest.fixture(autouse=True)
    def _import_providers(self):
        from anki_short_story.settings.initial_state import PROVIDERS, _build_providers_list
        self.PROVIDERS = PROVIDERS
        self._build_providers_list = _build_providers_list

    def test_openai_supports_structured_output(self) -> None:
        assert self.PROVIDERS["openai"].get("supports_structured_output") is True

    def test_gemini_supports_structured_output(self) -> None:
        assert self.PROVIDERS["gemini"].get("supports_structured_output") is True

    def test_local_supports_structured_output(self) -> None:
        assert self.PROVIDERS["local"].get("supports_structured_output") is True

    def test_anthropic_no_structured_output(self) -> None:
        assert self.PROVIDERS["anthropic"].get("supports_structured_output") is False

    def test_grok_no_structured_output(self) -> None:
        assert self.PROVIDERS["grok"].get("supports_structured_output") is False

    def test_deepseek_no_structured_output(self) -> None:
        assert self.PROVIDERS["deepseek"].get("supports_structured_output") is False

    def test_qwen_no_structured_output(self) -> None:
        assert self.PROVIDERS["qwen"].get("supports_structured_output") is False

    def test_gigachat_no_structured_output(self) -> None:
        assert self.PROVIDERS["gigachat"].get("supports_structured_output") is False

    def test_providers_list_includes_structured_flag(self) -> None:
        """_build_providers_list() output includes supports_structured_output for each provider."""
        providers = self._build_providers_list()
        for p in providers:
            assert "supports_structured_output" in p, (
                f"Provider {p['key']} missing supports_structured_output"
            )


# ===========================================================================
# 1b. Config schema validation
# ===========================================================================


class TestConfigSchemaStage2:
    """Config schema reflects Stage 2 changes."""

    @pytest.fixture(autouse=True)
    def _load_schema(self):
        import importlib.resources
        from pathlib import Path

        schema_path = (
            Path(__file__).parent.parent
            / "addon"
            / "anki_short_story"
            / "config.schema.json"
        )
        self.schema = json.loads(schema_path.read_text())

    def test_config_schema_accepts_tooltip_trigger(self) -> None:
        """tooltip_trigger field exists in schema with enum values."""
        props = self.schema["properties"]
        assert "tooltip_trigger" in props
        tt = props["tooltip_trigger"]
        assert tt["type"] == "string"
        assert "click" in tt.get("enum", [])
        assert "modifier_hover" in tt.get("enum", [])

    def test_config_schema_rejects_unknown_tooltip_trigger(self) -> None:
        """tooltip_trigger enum should not include arbitrary values."""
        props = self.schema["properties"]
        assert "tooltip_trigger" in props
        allowed = props["tooltip_trigger"].get("enum", [])
        assert "invalid" not in allowed

    def test_clickable_words_removed_from_schema(self) -> None:
        """clickable_words_in_story is NOT in config schema properties."""
        props = self.schema["properties"]
        assert "clickable_words_in_story" not in props


# ===========================================================================
# 1c. Prompt rendering — target_language replaces Language variable
# ===========================================================================


class TestAnnotatedPromptRendering:
    """Prompt rendering injects target_language as a template variable."""

    def test_annotated_prompt_uses_target_language(self) -> None:
        """build_variable_context includes target_language when annotated_mode is on."""
        from anki_short_story.story_service import build_variable_context

        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "prompt_variables": [],
        }
        context = build_variable_context(config)
        assert context.get("target_language") == "German"
        assert context.get("translation_language") == "English"

    def test_annotated_prompt_does_not_require_language_variable(self) -> None:
        """With annotated_mode on and no Language prompt variable, rendering succeeds."""
        from anki_short_story.prompt import render_prompt
        from anki_short_story.story_service import build_variable_context

        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "prompt_variables": [],  # No Language variable
        }
        context = build_variable_context(config)
        # Template uses target_language instead of Language
        template = "Write a story in {{ target_language }}. Cards: {% for c in cards %}{{ c.word }}{% endfor %}"
        cards = [{"word": "Haus", "definition": "house", "sentence": "", "again_count": 1}]
        result = render_prompt(cards, template, extra_context=context)
        assert result is not None
        assert "German" in result


# ===========================================================================
# 1d. Gemini structured output request formatting
# ===========================================================================


def _mock_response(data: dict) -> MagicMock:
    """Create a mock urllib response returning JSON data."""
    mock = MagicMock()
    mock.read.return_value = json.dumps(data).encode("utf-8")
    mock.__enter__ = lambda s: s
    mock.__exit__ = MagicMock(return_value=False)
    return mock


_GEMINI_SUCCESS = {
    "candidates": [
        {
            "content": {"parts": [{"text": "test story"}]},
            "finishReason": "STOP",
        }
    ]
}


class TestGeminiStructuredOutput:
    """Gemini request formatting with structured output."""

    @patch("urllib.request.urlopen")
    def test_call_gemini_with_structured_output(
        self, mock_urlopen: MagicMock
    ) -> None:
        """When structured_output is provided, request includes responseMimeType and responseSchema."""
        from anki_short_story.llm import _call_gemini

        mock_urlopen.return_value = _mock_response(_GEMINI_SUCCESS)

        schema = {"type": "object", "properties": {"paragraphs": {"type": "array"}}}
        config = {
            "api_key": "test-key",
            "model": "gemini-2.0-flash",
            "max_tokens": 2000,
            "structured_output": {"schema": schema},
        }

        _call_gemini("Write a story", config)

        call_args = mock_urlopen.call_args
        request = call_args[0][0]
        body = json.loads(request.data.decode("utf-8"))

        gen_config = body.get("generationConfig", {})
        assert gen_config.get("responseMimeType") == "application/json"
        assert "responseSchema" in gen_config

    @patch("urllib.request.urlopen")
    def test_call_gemini_without_structured_output(
        self, mock_urlopen: MagicMock
    ) -> None:
        """When structured_output is absent, no responseMimeType or responseSchema."""
        from anki_short_story.llm import _call_gemini

        mock_urlopen.return_value = _mock_response(_GEMINI_SUCCESS)

        config = {
            "api_key": "test-key",
            "model": "gemini-2.0-flash",
            "max_tokens": 2000,
        }

        _call_gemini("Write a story", config)

        call_args = mock_urlopen.call_args
        request = call_args[0][0]
        body = json.loads(request.data.decode("utf-8"))

        gen_config = body.get("generationConfig", {})
        assert "responseMimeType" not in gen_config
        assert "responseSchema" not in gen_config
