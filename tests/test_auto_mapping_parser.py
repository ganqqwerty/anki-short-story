"""Tests for auto_mapping.parser — JSON extraction and response parsing."""

import json

from anki_short_story.llm import strip_llm_fences
from anki_short_story.settings.auto_mapping.parser import parse_llm_response
from anki_short_story.settings.auto_mapping.types import FieldMapping

_FIELD_NAMES = ["Word", "Definition", "Sentence"]


# ---------------------------------------------------------------------------
# strip_llm_fences (moved from extract_json)
# ---------------------------------------------------------------------------

class TestStripLlmFences:
    def test_plain_json(self):
        assert strip_llm_fences('{"a": 1}') == '{"a": 1}'

    def test_strips_code_fence(self):
        text = '```json\n{"a": 1}\n```'
        assert strip_llm_fences(text) == '{"a": 1}'

    def test_strips_plain_fence(self):
        text = '```\n{"a": 1}\n```'
        assert strip_llm_fences(text) == '{"a": 1}'

    def test_strips_whitespace(self):
        assert strip_llm_fences('  {"a": 1}  ') == '{"a": 1}'

    def test_no_closing_fence(self):
        text = '```json\n{"a": 1}'
        assert strip_llm_fences(text) == '{"a": 1}'


# ---------------------------------------------------------------------------
# parse_llm_response
# ---------------------------------------------------------------------------

class TestParseResponse:
    def test_valid_mapping(self):
        response = json.dumps({
            "target_word": "Word",
            "definition": "Definition",
            "target_sentence": "Sentence",
        })
        mapping, not_lang, error = parse_llm_response(response, _FIELD_NAMES)
        assert error is None
        assert not_lang is False
        assert mapping == FieldMapping("Word", "Definition", "Sentence")

    def test_not_language(self):
        response = json.dumps({"not_language": True})
        mapping, not_lang, error = parse_llm_response(response, _FIELD_NAMES)
        assert error is None
        assert not_lang is True
        assert mapping is None

    def test_invalid_json(self):
        mapping, not_lang, error = parse_llm_response("not json at all", _FIELD_NAMES)
        assert error is not None
        assert "Invalid JSON" in error
        assert mapping is None
        assert not_lang is False

    def test_field_name_not_in_note_type(self):
        response = json.dumps({
            "target_word": "NonExistent",
            "definition": "Definition",
            "target_sentence": "Sentence",
        })
        mapping, not_lang, error = parse_llm_response(response, _FIELD_NAMES)
        assert error is not None
        assert "NonExistent" in error
        assert mapping is None

    def test_duplicate_field_mapping(self):
        response = json.dumps({
            "target_word": "Word",
            "definition": "Word",
            "target_sentence": "Sentence",
        })
        mapping, not_lang, error = parse_llm_response(response, _FIELD_NAMES)
        assert error is not None
        assert "different field" in error
        assert mapping is None

    def test_missing_key(self):
        response = json.dumps({
            "target_word": "Word",
            "definition": "Definition",
        })
        mapping, not_lang, error = parse_llm_response(response, _FIELD_NAMES)
        assert error is not None
        assert "Missing keys" in error

    def test_json_in_code_fence(self):
        response = '```json\n{"target_word": "Word", "definition": "Definition", "target_sentence": "Sentence"}\n```'
        mapping, not_lang, error = parse_llm_response(response, _FIELD_NAMES)
        assert error is None
        assert mapping == FieldMapping("Word", "Definition", "Sentence")

    def test_extra_keys_ignored(self):
        response = json.dumps({
            "target_word": "Word",
            "definition": "Definition",
            "target_sentence": "Sentence",
            "confidence": 0.95,
        })
        mapping, not_lang, error = parse_llm_response(response, _FIELD_NAMES)
        assert error is None
        assert mapping is not None

    def test_non_string_values(self):
        response = json.dumps({
            "target_word": 123,
            "definition": "Definition",
            "target_sentence": "Sentence",
        })
        mapping, not_lang, error = parse_llm_response(response, _FIELD_NAMES)
        assert error is not None
        assert "strings" in error

    def test_not_a_dict(self):
        response = json.dumps([1, 2, 3])
        mapping, not_lang, error = parse_llm_response(response, _FIELD_NAMES)
        assert error is not None
        assert "not a JSON object" in error
