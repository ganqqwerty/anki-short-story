"""Tests for story_service.py — pure story generation logic.

These tests run outside Anki via mocks in conftest.py.
"""

from unittest.mock import MagicMock, patch

from anki_short_story.story_service import (
    filter_cards_by_ids,
    generate_story,
    refine_story,
)

# ---------------------------------------------------------------------------
# filter_cards_by_ids — card filtering for interactive word removal
# ---------------------------------------------------------------------------


class TestFilterCardsByIds:
    """Tests for the card filtering function used when user removes words."""

    def test_none_card_ids_returns_all(self):
        """When card_ids is None, all cards should be returned."""
        all_cards = [
            {"card_id": 1, "word": "apple"},
            {"card_id": 2, "word": "banana"},
            {"card_id": 3, "word": "cherry"},
        ]
        result = filter_cards_by_ids(all_cards, None)
        assert result == all_cards
        assert len(result) == 3

    def test_empty_card_ids_returns_empty(self):
        """When card_ids is empty list, no cards should be returned."""
        all_cards = [
            {"card_id": 1, "word": "apple"},
            {"card_id": 2, "word": "banana"},
        ]
        result = filter_cards_by_ids(all_cards, [])
        assert result == []

    def test_filters_to_specified_ids(self):
        """Only cards with matching IDs should be returned."""
        all_cards = [
            {"card_id": 1, "word": "apple"},
            {"card_id": 2, "word": "banana"},
            {"card_id": 3, "word": "cherry"},
        ]
        result = filter_cards_by_ids(all_cards, [1, 3])
        assert len(result) == 2
        assert result[0]["word"] == "apple"
        assert result[1]["word"] == "cherry"

    def test_preserves_order(self):
        """Filtered cards should maintain their original order."""
        all_cards = [
            {"card_id": 3, "word": "cherry"},
            {"card_id": 1, "word": "apple"},
            {"card_id": 2, "word": "banana"},
        ]
        result = filter_cards_by_ids(all_cards, [2, 3])
        assert len(result) == 2
        assert result[0]["word"] == "cherry"  # card_id 3 comes first in original
        assert result[1]["word"] == "banana"  # card_id 2 comes second

    def test_ignores_nonexistent_ids(self):
        """IDs not in the card data should be silently ignored."""
        all_cards = [
            {"card_id": 1, "word": "apple"},
            {"card_id": 2, "word": "banana"},
        ]
        result = filter_cards_by_ids(all_cards, [1, 999, 1000])
        assert len(result) == 1
        assert result[0]["card_id"] == 1

    def test_single_card_filter(self):
        """Filtering to a single card should work."""
        all_cards = [
            {"card_id": 1, "word": "apple"},
            {"card_id": 2, "word": "banana"},
            {"card_id": 3, "word": "cherry"},
        ]
        result = filter_cards_by_ids(all_cards, [2])
        assert len(result) == 1
        assert result[0]["word"] == "banana"

    def test_all_cards_filtered(self):
        """Filtering to all card IDs should return all cards."""
        all_cards = [
            {"card_id": 1, "word": "apple"},
            {"card_id": 2, "word": "banana"},
        ]
        result = filter_cards_by_ids(all_cards, [1, 2])
        assert len(result) == 2

    def test_duplicate_ids_in_filter(self):
        """Duplicate IDs in filter list should not cause duplicates in result."""
        all_cards = [
            {"card_id": 1, "word": "apple"},
            {"card_id": 2, "word": "banana"},
        ]
        result = filter_cards_by_ids(all_cards, [1, 1, 1, 2, 2])
        assert len(result) == 2

    def test_empty_all_cards(self):
        """Empty input card data should return empty result."""
        result = filter_cards_by_ids([], [1, 2, 3])
        assert result == []

    def test_preserves_all_card_fields(self):
        """All fields in card data should be preserved after filtering."""
        all_cards = [
            {
                "card_id": 1,
                "word": "apple",
                "definition": "a fruit",
                "sentence": "I eat an apple",
                "again_count": "3",
            },
        ]
        result = filter_cards_by_ids(all_cards, [1])
        assert len(result) == 1
        assert result[0]["card_id"] == 1
        assert result[0]["word"] == "apple"
        assert result[0]["definition"] == "a fruit"
        assert result[0]["sentence"] == "I eat an apple"
        assert result[0]["again_count"] == "3"


# ---------------------------------------------------------------------------
# generate_story — pure story generation logic
# ---------------------------------------------------------------------------


class TestGenerateStory:
    """Tests for the core story generation function."""

    def test_returns_error_on_missing_api_key(self):
        """Should return error when API key is not configured."""
        config = {"llm": {"api_key": ""}}
        col = MagicMock()

        story, prompt, error = generate_story(col, config)

        assert story is None
        assert prompt is None
        assert "API key not configured" in error

    def test_returns_error_on_empty_api_key(self):
        """Should return error when API key is empty string."""
        config = {"llm": {}}  # No api_key at all
        col = MagicMock()

        story, prompt, error = generate_story(col, config)

        assert story is None
        assert prompt is None
        assert "API key not configured" in error

    @patch("anki_short_story.problematic_cards.extract_card_data")
    def test_returns_error_on_no_cards(self, mock_extract):
        """Should return error when no problematic cards found."""
        mock_extract.return_value = []
        config = {"llm": {"api_key": "sk-test"}}
        col = MagicMock()

        story, prompt, error = generate_story(col, config)

        assert story is None
        assert prompt is None
        assert "No problematic cards" in error

    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.problematic_cards.extract_card_data")
    def test_returns_error_on_invalid_template(self, mock_extract, mock_render):
        """Should return error when prompt template is invalid."""
        mock_extract.return_value = [{"card_id": 1, "word": "test"}]
        mock_render.return_value = None  # Invalid template
        config = {"llm": {"api_key": "sk-test"}}
        col = MagicMock()

        story, prompt, error = generate_story(col, config)

        assert story is None
        assert prompt is None
        assert "Invalid prompt template" in error

    @patch("anki_short_story.llm.call_llm")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.problematic_cards.extract_card_data")
    def test_returns_error_on_llm_failure(self, mock_extract, mock_render, mock_llm):
        """Should return error when LLM call fails."""
        mock_extract.return_value = [{"card_id": 1, "word": "test"}]
        mock_render.return_value = "rendered prompt"
        mock_llm.return_value = None  # LLM failed
        config = {"llm": {"api_key": "sk-test"}}
        col = MagicMock()

        story, prompt, error = generate_story(col, config)

        assert story is None
        assert prompt == "rendered prompt"  # Prompt was rendered before LLM failure
        assert "Failed to generate story" in error

    @patch("anki_short_story.llm.call_llm")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.problematic_cards.extract_card_data")
    def test_returns_story_on_success(self, mock_extract, mock_render, mock_llm):
        """Should return story text and prompt on successful generation."""
        mock_extract.return_value = [{"card_id": 1, "word": "apple"}]
        mock_render.return_value = "rendered prompt"
        mock_llm.return_value = "Once upon a time there was an apple."
        config = {"llm": {"api_key": "sk-test"}}
        col = MagicMock()

        story, prompt, error = generate_story(col, config)

        assert story == "Once upon a time there was an apple."
        assert prompt == "rendered prompt"
        assert error is None

    @patch("anki_short_story.llm.call_llm")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.problematic_cards.extract_card_data")
    def test_passes_deck_id_to_extract(self, mock_extract, mock_render, mock_llm):
        """Should pass deck_id to extract_card_data."""
        mock_extract.return_value = [{"card_id": 1, "word": "apple"}]
        mock_render.return_value = "rendered prompt"
        mock_llm.return_value = "story"
        config = {"llm": {"api_key": "sk-test"}}
        col = MagicMock()

        generate_story(col, config, deck_id=12345)

        mock_extract.assert_called_once()
        call_kwargs = mock_extract.call_args
        assert call_kwargs[1]["deck_id"] == 12345

    @patch("anki_short_story.llm.call_llm")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.problematic_cards.extract_card_data")
    def test_filters_by_card_ids(self, mock_extract, mock_render, mock_llm):
        """Should filter cards to only requested IDs."""
        mock_extract.return_value = [
            {"card_id": 1, "word": "apple"},
            {"card_id": 2, "word": "banana"},
            {"card_id": 3, "word": "cherry"},
        ]
        mock_render.return_value = "rendered prompt"
        mock_llm.return_value = "story"
        config = {"llm": {"api_key": "sk-test"}}
        col = MagicMock()

        generate_story(col, config, card_ids=[1, 3])

        # Check that render_prompt was called with filtered cards
        mock_render.assert_called_once()
        cards_passed = mock_render.call_args[0][0]
        assert len(cards_passed) == 2
        assert cards_passed[0]["word"] == "apple"
        assert cards_passed[1]["word"] == "cherry"

    @patch("anki_short_story.problematic_cards.extract_card_data")
    def test_returns_error_when_all_cards_filtered_out(self, mock_extract):
        """Should return error when card_ids filters out all cards."""
        mock_extract.return_value = [
            {"card_id": 1, "word": "apple"},
            {"card_id": 2, "word": "banana"},
        ]
        config = {"llm": {"api_key": "sk-test"}}
        col = MagicMock()

        story, prompt, error = generate_story(col, config, card_ids=[999])

        assert story is None
        assert prompt is None
        assert "No problematic cards" in error

    @patch("anki_short_story.llm.call_llm")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.problematic_cards.extract_card_data")
    def test_uses_config_settings(self, mock_extract, mock_render, mock_llm):
        """Should use card_selection settings from config."""
        mock_extract.return_value = [{"card_id": 1, "word": "apple"}]
        mock_render.return_value = "prompt"
        mock_llm.return_value = "story"
        config = {
            "llm": {"api_key": "sk-test", "prompt_template": "custom template"},
            "card_selection": {"limit": 5, "days_back": 7},
        }
        col = MagicMock()

        generate_story(col, config)

        # Check extract_card_data was called with correct settings
        call_kwargs = mock_extract.call_args[1]
        assert call_kwargs["limit"] == 5
        assert call_kwargs["days_back"] == 7


# ---------------------------------------------------------------------------
# refine_story — story refinement via conversation history
# ---------------------------------------------------------------------------


class TestRefineStory:
    """Tests for the story refinement function."""

    def test_returns_error_on_missing_api_key(self):
        """Should return error when API key is not configured."""
        config = {"llm": {"api_key": ""}}
        conversation = [
            {"role": "user", "content": "prompt"},
            {"role": "assistant", "content": "story"},
        ]

        story, conv, error = refine_story(config, conversation, "Make it shorter")

        assert story is None
        assert conv is None
        assert "API key not configured" in error

    @patch("anki_short_story.llm.call_llm")
    def test_returns_error_on_llm_failure(self, mock_llm):
        """Should return error when LLM call fails."""
        mock_llm.return_value = None
        config = {"llm": {"api_key": "sk-test"}}
        conversation = [
            {"role": "user", "content": "prompt"},
            {"role": "assistant", "content": "story"},
        ]

        story, conv, error = refine_story(config, conversation, "Make it shorter")

        assert story is None
        assert conv is None
        assert "Failed to refine story" in error

    @patch("anki_short_story.llm.call_llm")
    def test_returns_refined_story_on_success(self, mock_llm):
        """Should return refined story text on success."""
        mock_llm.return_value = "A shorter story."
        config = {"llm": {"api_key": "sk-test"}}
        conversation = [
            {"role": "user", "content": "prompt"},
            {"role": "assistant", "content": "original story"},
        ]

        story, conv, error = refine_story(config, conversation, "Make it shorter")

        assert story == "A shorter story."
        assert error is None

    @patch("anki_short_story.llm.call_llm")
    def test_appends_tweak_to_conversation(self, mock_llm):
        """Should send conversation + tweak prompt to LLM."""
        captured_messages = []

        def capture_call(messages, config):
            # Capture a snapshot of messages at call time (before mutation)
            captured_messages.extend(list(messages))
            return "refined"

        mock_llm.side_effect = capture_call
        config = {"llm": {"api_key": "sk-test"}}
        conversation = [
            {"role": "user", "content": "original prompt"},
            {"role": "assistant", "content": "original story"},
        ]

        refine_story(config, conversation, "Make it shorter")

        assert len(captured_messages) == 3
        assert captured_messages[2] == {"role": "user", "content": "Make it shorter"}

    @patch("anki_short_story.llm.call_llm")
    def test_returns_updated_conversation_with_response(self, mock_llm):
        """Should return conversation with tweak + assistant response appended."""
        mock_llm.return_value = "refined story"
        config = {"llm": {"api_key": "sk-test"}}
        conversation = [
            {"role": "user", "content": "original prompt"},
            {"role": "assistant", "content": "original story"},
        ]

        story, conv, error = refine_story(config, conversation, "Make it shorter")

        assert len(conv) == 4
        assert conv[0] == {"role": "user", "content": "original prompt"}
        assert conv[1] == {"role": "assistant", "content": "original story"}
        assert conv[2] == {"role": "user", "content": "Make it shorter"}
        assert conv[3] == {"role": "assistant", "content": "refined story"}

    @patch("anki_short_story.llm.call_llm")
    def test_does_not_mutate_original_conversation(self, mock_llm):
        """Should not modify the original conversation list."""
        mock_llm.return_value = "refined"
        config = {"llm": {"api_key": "sk-test"}}
        conversation = [
            {"role": "user", "content": "prompt"},
            {"role": "assistant", "content": "story"},
        ]
        original_len = len(conversation)

        refine_story(config, conversation, "tweak")

        assert len(conversation) == original_len
