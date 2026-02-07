"""Tests for pycmd bridge command parsing.

These tests document the expected format for JavaScript-to-Python
communication used in congrats_page.py and reviewer_menu.py bridge handlers.

Tests run outside Anki via mocks in conftest.py.
"""

import json


# ---------------------------------------------------------------------------
# Bridge command parsing — tests for pycmd command format
# ---------------------------------------------------------------------------


class TestBridgeCommandParsing:
    """Tests for parsing pycmd bridge commands from JavaScript.

    These tests verify the expected command format for JavaScript-to-Python
    communication. The parsing patterns tested here are used in:
    - congrats_page.py: _setup_bridge_handler()
    - reviewer_menu.py: StoryWebDialog._on_bridge_cmd()
    """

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
