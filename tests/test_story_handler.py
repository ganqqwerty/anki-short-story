"""Tests for story_handler.py — card filtering and story generation logic.

These tests run outside Anki via mocks in conftest.py.
"""

import json

from anki_short_story.story_handler import filter_cards_by_ids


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
# Bridge command parsing — tests for pycmd command format
# ---------------------------------------------------------------------------


class TestBridgeCommandParsing:
    """Tests for parsing pycmd bridge commands from JavaScript."""

    def test_parse_generate_story_command(self):
        """generate_story: command should parse JSON card IDs correctly."""
        url = "generate_story:[1,2,3]"
        prefix = "generate_story:"
        card_ids_json = url[len(prefix):]
        card_ids = json.loads(card_ids_json)
        assert card_ids == [1, 2, 3]

    def test_parse_generate_story_empty_array(self):
        """generate_story: with empty array should parse correctly."""
        url = "generate_story:[]"
        prefix = "generate_story:"
        card_ids_json = url[len(prefix):]
        card_ids = json.loads(card_ids_json)
        assert card_ids == []

    def test_parse_generate_story_single_id(self):
        """generate_story: with single ID should parse correctly."""
        url = "generate_story:[42]"
        prefix = "generate_story:"
        card_ids_json = url[len(prefix):]
        card_ids = json.loads(card_ids_json)
        assert card_ids == [42]

    def test_parse_generate_story_large_ids(self):
        """generate_story: with large card IDs should parse correctly."""
        url = "generate_story:[1234567890123,9876543210987]"
        prefix = "generate_story:"
        card_ids_json = url[len(prefix):]
        card_ids = json.loads(card_ids_json)
        assert card_ids == [1234567890123, 9876543210987]

    def test_parse_open_browser_command(self):
        """open_browser: command should parse card ID correctly."""
        url = "open_browser:12345"
        prefix = "open_browser:"
        card_id = int(url[len(prefix):])
        assert card_id == 12345

    def test_parse_open_browser_large_id(self):
        """open_browser: with large card ID should parse correctly."""
        url = "open_browser:1234567890123"
        prefix = "open_browser:"
        card_id = int(url[len(prefix):])
        assert card_id == 1234567890123

    def test_command_prefix_detection(self):
        """Commands should be detected by their prefix."""
        assert "generate_story:[1,2]".startswith("generate_story:")
        assert "open_browser:123".startswith("open_browser:")
        assert not "other_command:123".startswith("generate_story:")
        assert not "generate_story:[1,2]".startswith("open_browser:")
