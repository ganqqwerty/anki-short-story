"""Tests for auto_mapping.prompt — LLM prompt construction."""

from anki_short_story.settings.auto_mapping.prompt import build_prompt


class TestBuildPrompt:
    def test_includes_field_names(self):
        messages = build_prompt("German Basic", ["Front", "Back", "Example"], [])
        content = messages[0]["content"]
        assert "Front" in content
        assert "Back" in content
        assert "Example" in content

    def test_includes_model_name(self):
        messages = build_prompt("German Basic", ["Front", "Back", "Example"], [])
        content = messages[0]["content"]
        assert "German Basic" in content

    def test_includes_sample_content(self):
        samples = [{"Front": "die Katze", "Back": "the cat", "Example": "Die Katze sitzt."}]
        messages = build_prompt("German", ["Front", "Back", "Example"], samples)
        content = messages[0]["content"]
        assert "die Katze" in content
        assert "the cat" in content
        assert "Die Katze sitzt." in content

    def test_no_samples_says_field_names_only(self):
        messages = build_prompt("German", ["Front", "Back", "Example"], [])
        content = messages[0]["content"]
        assert "field names only" in content.lower()

    def test_returns_single_user_message(self):
        messages = build_prompt("German", ["Front", "Back", "Example"], [])
        assert len(messages) == 1
        assert messages[0]["role"] == "user"

    def test_contains_json_format_instructions(self):
        messages = build_prompt("German", ["Front", "Back", "Example"], [])
        content = messages[0]["content"]
        assert "target_word" in content
        assert "definition" in content
        assert "target_sentence" in content
        assert "not_language" in content
