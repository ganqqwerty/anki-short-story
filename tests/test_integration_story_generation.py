"""Integration tests against a real anki.Collection.

These tests exercise the full path from SQL queries through field
extraction to story rendering, mocking only the LLM call. They serve as
a living contract for the Anki Collection API surface:

    $UV run pytest tests/test_integration_story_generation.py -v

They skip automatically when run outside Anki's uv environment (e.g.,
in CI without the Anki package installed). To run them locally:

    /Applications/Anki.app/Contents/MacOS/uv run pytest \
        tests/test_integration_story_generation.py -v

If any test breaks after an Anki upgrade, the failure pinpoints which
col.* API changed.
"""

import os
import tempfile
from unittest.mock import patch

import pytest

anki_collection = pytest.importorskip(
    "anki.collection",
    reason="anki.collection not available — run inside Anki's uv environment",
)


@pytest.fixture
def anki_col():
    """Open a real anki.Collection on a fresh temp SQLite database."""
    with tempfile.TemporaryDirectory() as tmp:
        col = anki_collection.Collection(os.path.join(tmp, "test.anki2"))

        # Create a test note type with three fields
        model = col.models.new("Test Language")
        for field_name in ["Word", "Definition", "Sentence"]:
            field = col.models.new_field(field_name)
            col.models.add_field(model, field)
        template = col.models.new_template("Card 1")
        template["qfmt"] = "{{Word}}"
        template["afmt"] = "{{Definition}}"
        col.models.add_template(model, template)
        col.models.add(model)

        yield col
        col.close()


def _make_config(col):
    """Return a minimal config dict for the test note type."""
    model = col.models.by_name("Test Language")
    model_id = str(model["id"])
    return {
        "mappings": {
            model_id: {
                "target_word": "Word",
                "definition": "Definition",
                "target_sentence": "Sentence",
            }
        },
        "llm": {
            "api_key": "sk-test",
            "provider": "openai",
            "model": "gpt-4o-mini",
            "prompt_template": "Write a story with a playful tone.",
            "prompt_card_fields": ["word", "sentence"],
        },
        "target_language": "German",
        "translation_language": "English",
        "card_selection": {"limit": 10, "days_back": 7, "strategy": "most_fails", "suspended": "exclude"},
    }


def _add_card(col, word: str, definition: str, sentence: str) -> int:
    """Add a note/card to the collection. Returns the card ID."""
    import time

    model = col.models.by_name("Test Language")
    note = col.new_note(model)
    note.fields[0] = word
    note.fields[1] = definition
    note.fields[2] = sentence
    col.add_note(note, col.decks.get_current_id())
    cards = note.cards()
    cid = cards[0].id

    # Insert fake revlog entry (ease=1 = "Again") so most_fails strategy finds the card
    base_ts = int(time.time() * 1000)
    col.db.executemany(
        "INSERT INTO revlog (id, cid, usn, ease, ivl, lastIvl, factor, time, type)"
        " VALUES (?, ?, -1, 1, -60, -60, 2500, 60000, 0)",
        [[base_ts, cid]],
    )
    return cid


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestGetCardDataByIds:

    def test_returns_field_values(self, anki_col):
        from anki_short_story.story_service import get_card_data_by_ids

        cid = _add_card(anki_col, "apple", "a fruit", "eat an apple")
        config = _make_config(anki_col)

        result = get_card_data_by_ids(anki_col, config, [cid])

        assert len(result) == 1
        assert result[0]["word"] == "apple"
        assert result[0]["definition"] == "a fruit"
        assert result[0]["sentence"] == "eat an apple"
        assert result[0]["card_id"] == cid

    def test_config_missing_mapping_returns_empty(self, anki_col):
        from anki_short_story.story_service import get_card_data_by_ids

        cid = _add_card(anki_col, "apple", "a fruit", "eat an apple")
        # Config with no mappings
        result = get_card_data_by_ids(anki_col, {"mappings": {}}, [cid])

        assert result == []


class TestGenerateStoryFullPipeline:

    @patch("anki_short_story.llm.call_llm_v2")
    def test_full_pipeline_mocking_llm(self, mock_llm, anki_col):
        """The full generate_story() pipeline runs end-to-end."""
        from anki_short_story.errors import LLMResult
        from anki_short_story.story_service import generate_story

        mock_llm.return_value = LLMResult(content="Once upon a time...", error=None)

        _add_card(anki_col, "apple", "a fruit", "eat an apple")
        config = _make_config(anki_col)

        story, prompt, error, truncated = generate_story(anki_col, config)

        assert story == "Once upon a time..."
        assert error is None
        assert prompt is not None
        assert "apple" in prompt
        mock_llm.assert_called_once()

    def test_no_api_key_returns_error(self, anki_col):
        from anki_short_story.story_service import generate_story

        config = _make_config(anki_col)
        config["llm"]["api_key"] = ""

        story, prompt, error, truncated = generate_story(anki_col, config)

        assert story is None
        assert "API key" in (error or "")
