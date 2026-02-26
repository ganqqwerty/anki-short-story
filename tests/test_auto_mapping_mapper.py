"""Tests for auto_mapping public API — auto_map_note_type, auto_map_all_note_types."""

import json
from typing import Union
from unittest.mock import MagicMock, patch

from anki_short_story.errors import LLMResult, auth_error
from anki_short_story.settings.auto_mapping import (
    AutoMappingResult,
    FieldMapping,
    auto_map_all_note_types,
    auto_map_note_type,
)

# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _col(
    *,
    models: Union[dict[int, tuple[str, list[str]]], None] = None,
    notes: Union[dict[int, tuple[int, list[str]]], None] = None,
):
    """Build a mock collection for mapper tests.

    models – {model_id: (model_name, [field_names])}
    notes  – {note_id: (model_id, [field_values])}
    """
    if models is None:
        models = {}
    if notes is None:
        notes = {}

    col = MagicMock()

    def _get_model(mid):
        if mid not in models:
            return None
        name, fields = models[mid]
        return {
            "name": name,
            "flds": [{"name": f, "ord": i} for i, f in enumerate(fields)],
        }

    col.models.get = _get_model

    # all_names_and_ids
    nt_list = []
    for mid, (name, _fields) in models.items():
        nt = MagicMock()
        nt.id = mid
        nt.name = name
        nt_list.append(nt)
    col.models.all_names_and_ids.return_value = nt_list

    # db.all for note queries
    def _db_all(sql, *params):
        if "mid" in sql.lower():
            target_mid = params[0]
            limit = params[1] if len(params) > 1 else 999
            matching = [(nid,) for nid, (m, _) in notes.items() if m == target_mid]
            return matching[:limit]
        return []

    col.db.all = _db_all

    # get_note
    def _get_note(nid):
        if nid not in notes:
            raise Exception(f"note {nid} not found")
        _mid, fields = notes[nid]
        note = MagicMock()
        note.mid = _mid
        note.fields = fields
        return note

    col.get_note = _get_note

    return col


# ---------------------------------------------------------------------------
# auto_map_note_type — end-to-end with mocked LLM
# ---------------------------------------------------------------------------

class TestAutoMapNoteType:
    @patch("anki_short_story.settings.auto_mapping.mapper.call_llm_v2")
    def test_success(self, mock_llm):
        mock_llm.return_value = LLMResult(content=json.dumps({
            "target_word": "Word",
            "definition": "Definition",
            "target_sentence": "Sentence",
        }))
        col = _col(
            models={100: ("German Basic", ["Word", "Definition", "Sentence"])},
            notes={1: (100, ["hallo", "hello", "Hallo Welt"])},
        )
        result = auto_map_note_type(col, 100, {"api_key": "test"})
        assert result.error is None
        assert result.not_language is False
        assert result.mapping == FieldMapping("Word", "Definition", "Sentence")
        assert result.model_id == 100
        assert result.model_name == "German Basic"

    @patch("anki_short_story.settings.auto_mapping.mapper.call_llm_v2")
    def test_not_language(self, mock_llm):
        mock_llm.return_value = LLMResult(content=json.dumps({"not_language": True}))
        col = _col(
            models={100: ("Math Formulas", ["Front", "Back", "Extra"])},
            notes={1: (100, ["2+2", "4", "arithmetic"])},
        )
        result = auto_map_note_type(col, 100, {"api_key": "test"})
        assert result.error is None
        assert result.not_language is True
        assert result.mapping is None

    @patch("anki_short_story.settings.auto_mapping.mapper.call_llm_v2")
    def test_llm_returns_none(self, mock_llm):
        mock_llm.return_value = LLMResult(content=None, error=auth_error("openai", 401))
        col = _col(
            models={100: ("German", ["Word", "Definition", "Sentence"])},
            notes={1: (100, ["hallo", "hello", "Hallo Welt"])},
        )
        result = auto_map_note_type(col, 100, {"api_key": "test"})
        assert result.error is not None
        assert "Authentication failed" in result.error or "API key" in result.error

    @patch("anki_short_story.settings.auto_mapping.mapper.call_llm_v2")
    def test_retry_on_malformed_json(self, mock_llm):
        """First call returns bad JSON, second call succeeds."""
        good = json.dumps({
            "target_word": "Word",
            "definition": "Definition",
            "target_sentence": "Sentence",
        })
        mock_llm.side_effect = [
            LLMResult(content="this is not json"),
            LLMResult(content=good)
        ]
        col = _col(
            models={100: ("German", ["Word", "Definition", "Sentence"])},
            notes={1: (100, ["hallo", "hello", "Hallo Welt"])},
        )
        result = auto_map_note_type(col, 100, {"api_key": "test"})
        assert result.error is None
        assert result.mapping is not None
        assert mock_llm.call_count == 2

    @patch("anki_short_story.settings.auto_mapping.mapper.call_llm_v2")
    def test_retry_sends_correction_message(self, mock_llm):
        """On bad JSON, retry should include the bad response and a correction request."""
        good = json.dumps({
            "target_word": "Word",
            "definition": "Definition",
            "target_sentence": "Sentence",
        })
        mock_llm.side_effect = [
            LLMResult(content="bad json"),
            LLMResult(content=good)
        ]
        col = _col(
            models={100: ("German", ["Word", "Definition", "Sentence"])},
            notes={1: (100, ["hallo", "hello", "test"])},
        )
        auto_map_note_type(col, 100, {"api_key": "test"})

        # Second call should have the original messages + assistant bad response + user correction
        second_call_messages = mock_llm.call_args_list[1][0][0]
        assert len(second_call_messages) == 3  # original + assistant + user correction
        assert second_call_messages[1]["role"] == "assistant"
        assert second_call_messages[1]["content"] == "bad json"
        assert second_call_messages[2]["role"] == "user"
        assert "not valid" in second_call_messages[2]["content"].lower()

    @patch("anki_short_story.settings.auto_mapping.mapper.call_llm_v2")
    def test_retries_exhausted(self, mock_llm):
        """All 3 attempts return bad JSON -> error."""
        mock_llm.return_value = LLMResult(content="still not json")
        col = _col(
            models={100: ("German", ["Word", "Definition", "Sentence"])},
            notes={1: (100, ["hallo", "hello", "Hallo Welt"])},
        )
        result = auto_map_note_type(col, 100, {"api_key": "test"})
        assert result.error is not None
        assert "Failed after" in result.error
        assert mock_llm.call_count == 3  # 1 initial + 2 retries

    def test_model_not_found(self):
        col = _col(models={})
        result = auto_map_note_type(col, 999, {"api_key": "test"})
        assert result.error is not None
        assert "not found" in result.error

    def test_fewer_than_3_fields(self):
        col = _col(models={100: ("Simple", ["Front", "Back"])})
        result = auto_map_note_type(col, 100, {"api_key": "test"})
        assert result.error is not None
        assert "2 fields" in result.error

    @patch("anki_short_story.settings.auto_mapping.mapper.call_llm_v2")
    def test_no_sample_cards_uses_field_names_only(self, mock_llm):
        """Note type with 0 cards should still attempt mapping with names only."""
        mock_llm.return_value = LLMResult(content=json.dumps({
            "target_word": "Word",
            "definition": "Definition",
            "target_sentence": "Sentence",
        }))
        col = _col(
            models={100: ("German", ["Word", "Definition", "Sentence"])},
            notes={},  # no notes
        )
        result = auto_map_note_type(col, 100, {"api_key": "test"})
        assert result.error is None
        assert result.mapping is not None

        # Verify prompt mentions "field names only"
        call_messages = mock_llm.call_args[0][0]
        assert "field names only" in call_messages[0]["content"].lower()


# ---------------------------------------------------------------------------
# auto_map_all_note_types
# ---------------------------------------------------------------------------

class TestAutoMapAll:
    @patch("anki_short_story.settings.auto_mapping.mapper.auto_map_note_type")
    def test_maps_all_types(self, mock_single):
        mock_single.side_effect = [
            AutoMappingResult(model_id=100, model_name="German", mapping=None, not_language=False, error=None),
            AutoMappingResult(model_id=200, model_name="French", mapping=None, not_language=False, error=None),
        ]
        col = _col(
            models={100: ("German", ["A", "B", "C"]), 200: ("French", ["X", "Y", "Z"])},
        )
        results = auto_map_all_note_types(col, {"api_key": "test"})
        assert len(results) == 2
        returned_model_ids = {r.model_id for r in results}
        assert 100 in returned_model_ids
        assert 200 in returned_model_ids

    @patch("anki_short_story.settings.auto_mapping.mapper.auto_map_note_type")
    def test_skips_specified_ids(self, mock_single):
        mock_single.return_value = AutoMappingResult(
            model_id=0, model_name="", mapping=None, not_language=False, error=None,
        )
        col = _col(
            models={100: ("German", ["A", "B", "C"]), 200: ("French", ["X", "Y", "Z"])},
        )
        results = auto_map_all_note_types(col, {"api_key": "test"}, skip_model_ids={100})
        assert mock_single.call_count == 1
        assert len(results) == 1
        # Verify it was called with model_id 200, not 100
        mock_single.assert_called_once_with(col, 200, {"api_key": "test"})

    @patch("anki_short_story.settings.auto_mapping.mapper.auto_map_note_type")
    def test_empty_skip_set(self, mock_single):
        mock_single.return_value = AutoMappingResult(
            model_id=0, model_name="", mapping=None, not_language=False, error=None,
        )
        col = _col(
            models={100: ("German", ["A", "B", "C"])},
        )
        results = auto_map_all_note_types(col, {"api_key": "test"}, skip_model_ids=set())
        assert mock_single.call_count == 1
        assert len(results) == 1
