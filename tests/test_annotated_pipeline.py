"""Integration tests for the annotated story generation pipeline.

Tests the service layer with mocked LLM but real parsing/validation.
Verifies that generate_story() in annotated mode returns structured data
plus reconstructed plain text.

All tests are expected to FAIL until Stage 1 implementation lands — the
service layer does not yet handle annotated_mode config.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

# Allow importing fixtures from e2e/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from e2e.fixtures.annotated_story import (
    make_annotated_fixture_json,
)

from anki_short_story.errors import LLMResult
from anki_short_story.story_service import generate_story

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_MODEL_ID = 100
_MODEL_FIELDS = ["Front", "Def", "Sent"]
_FULL_MAPPING = {
    "target_word": "Front",
    "definition": "Def",
    "target_sentence": "Sent",
}

_BASE_CONFIG = {
    "llm": {
        "api_key": "sk-test",
        "provider": "local",
        "model": "test",
        "max_tokens": 2000,
        "base_url": "http://127.0.0.1:1/v1",
    },
    "mappings": {str(_MODEL_ID): _FULL_MAPPING},
    "card_selection": {
        "strategy": "most_fails",
        "days_back": 0,
        "suspended": "exclude",
        "limit": 10,
        "randomize_order": False,
    },
}


def _annotated_config() -> dict:
    """Config with annotated mode enabled."""
    cfg = json.loads(json.dumps(_BASE_CONFIG))
    cfg["annotated_mode"] = True
    cfg["target_language"] = "German"
    cfg["translation_language"] = "English"
    return cfg


def _plain_config() -> dict:
    """Config with annotated mode disabled (current default)."""
    cfg = json.loads(json.dumps(_BASE_CONFIG))
    cfg["annotated_mode"] = False
    cfg["target_language"] = "German"
    cfg["translation_language"] = "English"
    return cfg


def _mock_col() -> MagicMock:
    """Minimal mock collection."""
    col = MagicMock()
    return col


_CARD_DATA = [
    {"card_id": 1001, "word": "aufstehen", "definition": "to get up", "sentence": "Er steht auf.", "again_count": 3},
]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestAnnotatedPipeline:

    @patch("anki_short_story.llm.call_llm_v2")
    def test_generate_story_annotated_returns_story_data(
        self, mock_llm: MagicMock
    ) -> None:
        """Annotated mode: result contains story_data (parsed) and story_text (plain)."""
        mock_llm.return_value = LLMResult(
            content=make_annotated_fixture_json(), error=None, truncated=False,
        )

        config = _annotated_config()
        story, prompt, error, truncated = generate_story(
            _mock_col(), config, card_data=_CARD_DATA,
        )

        assert error is None
        # In annotated mode, the return should include structured data.
        # The exact return shape will be determined by implementation,
        # but we expect story_data to be present as a dict with "paragraphs".
        # This test validates the contract once the implementation exists.
        assert story is not None
        # story should be the reconstructed plain text, not JSON
        assert "{" not in story  # plain text, not JSON

    @patch("anki_short_story.llm.call_llm_v2")
    def test_generate_story_annotated_returns_story_text_for_conversation(
        self, mock_llm: MagicMock
    ) -> None:
        """Annotated mode: plain text is returned for conversation history."""
        mock_llm.return_value = LLMResult(
            content=make_annotated_fixture_json(), error=None, truncated=False,
        )

        config = _annotated_config()
        story, prompt, error, truncated = generate_story(
            _mock_col(), config, card_data=_CARD_DATA,
        )

        assert error is None
        # The returned story text should contain human-readable sentences
        assert "Er steht" in story
        assert "guter Tag" in story

    @patch("anki_short_story.llm.call_llm_v2")
    def test_generate_story_plain_mode_unchanged(
        self, mock_llm: MagicMock
    ) -> None:
        """Plain mode: returns story string, same shape as current behavior."""
        plain_html = "<p>Es war einmal ein Test.</p>"
        mock_llm.return_value = LLMResult(
            content=plain_html, error=None, truncated=False,
        )

        config = _plain_config()
        story, prompt, error, truncated = generate_story(
            _mock_col(), config, card_data=_CARD_DATA,
        )

        assert error is None
        assert story == plain_html

    @patch("anki_short_story.llm.call_llm_v2")
    def test_generate_story_annotated_invalid_json_raises(
        self, mock_llm: MagicMock
    ) -> None:
        """Annotated mode: LLM returns non-JSON -> error returned."""
        mock_llm.return_value = LLMResult(
            content="This is not JSON at all", error=None, truncated=False,
        )

        config = _annotated_config()
        story, prompt, error, truncated = generate_story(
            _mock_col(), config, card_data=_CARD_DATA,
        )

        assert error is not None
        assert story is None

    @patch("anki_short_story.llm.call_llm_v2")
    def test_generate_story_annotated_wrong_schema_raises(
        self, mock_llm: MagicMock
    ) -> None:
        """Annotated mode: LLM returns valid JSON but wrong schema -> error."""
        mock_llm.return_value = LLMResult(
            content=json.dumps({"foo": 1}), error=None, truncated=False,
        )

        config = _annotated_config()
        story, prompt, error, truncated = generate_story(
            _mock_col(), config, card_data=_CARD_DATA,
        )

        assert error is not None
        assert story is None

    @patch("anki_short_story.llm.call_llm_v2")
    def test_generate_story_annotated_removes_legacy_link_instructions_and_appends_suffix(
        self, mock_llm: MagicMock
    ) -> None:
        """Annotated mode should not send legacy HTML-link instructions to the LLM."""
        captured: dict = {}

        def _capture(prompt: str, llm_config: dict) -> LLMResult:
            captured["prompt"] = prompt
            captured["llm_config"] = llm_config
            return LLMResult(
                content=make_annotated_fixture_json(), error=None, truncated=False,
            )

        mock_llm.side_effect = _capture

        config = _annotated_config()
        config["llm"]["prompt_template"] = (
            "Create a story in {{ target_language }}.\n\n"
            "Links formation: \n"
            "When you use one of the words from the list I gave you need to wrap it "
            "a span with onclick: <span class=\"story-word\">WORD</span>."
        )

        story, prompt, error, truncated = generate_story(
            _mock_col(), config, card_data=_CARD_DATA,
        )

        assert error is None
        assert story is not None
        sent_prompt = captured["prompt"]
        sent_config = captured["llm_config"]
        assert "Create a story in German." in sent_prompt
        assert "story-word" not in sent_prompt
        assert "SYSTEM ANNOTATED MODE REQUIREMENTS" in sent_prompt
        assert "Selected cards with authoritative ids" not in sent_prompt
        assert sent_config["structured_output"]["schema"]["type"] == "object"
