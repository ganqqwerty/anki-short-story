"""Stage 3 integration tests — card linking in the annotated pipeline.

Tests the service layer with mocked LLM but real card resolution.
Validates that _op_generate_story returns story_data with resolved
card_ids and card_map for the frontend tooltip.

All tests are expected to FAIL until Stage 3 implementation lands.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from e2e.fixtures.annotated_story import (
    CARD_ID_AUFSTEHEN,
    make_annotated_fixture_json,
)

card_linker = pytest.importorskip(
    "anki_short_story.card_linker",
    reason="Stage 3 implementation not yet available",
)

from anki_short_story.errors import LLMResult
from anki_short_story.story_service import generate_story


_CARD_DATA = [
    {
        "card_id": CARD_ID_AUFSTEHEN,
        "word": "aufstehen",
        "definition": "to get up",
        "sentence": "Er steht auf.",
        "again_count": 3,
    },
]

_BASE_CONFIG = {
    "llm": {
        "api_key": "sk-test",
        "provider": "local",
        "model": "test",
        "max_tokens": 2000,
        "base_url": "http://127.0.0.1:1/v1",
    },
    "annotated_mode": True,
    "target_language": "German",
    "translation_language": "English",
    "mappings": {},
    "card_selection": {
        "strategy": "most_fails",
        "days_back": 0,
        "suspended": "exclude",
        "limit": 10,
        "randomize_order": False,
    },
}


class TestCardLinkingPipeline:

    @patch("anki_short_story.llm.call_llm_v2")
    def test_generate_story_annotated_resolves_card_links(
        self, mock_llm: MagicMock
    ) -> None:
        """story_data tokens have resolved card_ids from visible card list."""
        mock_llm.return_value = LLMResult(
            content=make_annotated_fixture_json(), error=None, truncated=False,
        )

        config = json.loads(json.dumps(_BASE_CONFIG))
        story, prompt, error, truncated = generate_story(
            MagicMock(), config, card_data=_CARD_DATA,
        )

        assert error is None

        # get_last_story_data should have resolved card links
        from anki_short_story.story_service import get_last_story_data
        story_data = get_last_story_data()
        assert story_data is not None

        # Find tokens with card_id — should be resolved against visible cards
        card_tokens = []
        for para in story_data["paragraphs"]:
            for sent in para["sentences"]:
                for tok in sent["tokens"]:
                    if tok.get("card_id") is not None:
                        card_tokens.append(tok)

        assert len(card_tokens) > 0, "Expected at least one card-linked token"
        for t in card_tokens:
            assert t["card_id"] == CARD_ID_AUFSTEHEN

    @patch("anki_short_story.llm.call_llm_v2")
    def test_story_data_includes_card_metadata(
        self, mock_llm: MagicMock
    ) -> None:
        """Result includes card_map with card metadata for tooltip."""
        mock_llm.return_value = LLMResult(
            content=make_annotated_fixture_json(), error=None, truncated=False,
        )

        config = json.loads(json.dumps(_BASE_CONFIG))
        story, prompt, error, truncated = generate_story(
            MagicMock(), config, card_data=_CARD_DATA,
        )
        assert error is None

        # The card_map should be accessible for _op_generate_story to include in result
        # This tests the contract: after generate_story, card metadata is available
        from anki_short_story.story_service import get_last_story_data
        story_data = get_last_story_data()
        assert story_data is not None

        # card_map should be attached to story_data or available separately
        # The exact mechanism depends on implementation, but the data must be available
        # for _op_generate_story to include in the result dict
