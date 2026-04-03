"""Tests for annotated-mode schema validation, text reconstruction, and sentence marking.

These tests target modules that will be created during Stage 1 implementation:
- anki_short_story.annotated_schema  (schema constant + validate)
- anki_short_story.annotated_parsing (reconstruct, validate_sentence, mark_sentences)

All tests are expected to FAIL (ImportError) until the implementation lands.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

# Allow importing fixtures from e2e/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from e2e.fixtures.annotated_story import (
    CARD_ID_AUFSTEHEN,
    make_annotated_fixture,
    make_degraded_fixture,
    make_minimal_valid_fixture,
)

# --- Imports from modules that don't exist yet (Stage 1 implementation) ---
# Skip entire module if implementation hasn't landed yet.
annotated_schema = pytest.importorskip(
    "anki_short_story.annotated_schema",
    reason="Stage 1 implementation not yet available",
)
annotated_parsing = pytest.importorskip(
    "anki_short_story.annotated_parsing",
    reason="Stage 1 implementation not yet available",
)

ANNOTATED_STORY_SCHEMA = annotated_schema.ANNOTATED_STORY_SCHEMA
validate_annotated_response = annotated_schema.validate_annotated_response
mark_sentences = annotated_parsing.mark_sentences
reconstruct_sentence_text = annotated_parsing.reconstruct_sentence_text
reconstruct_story_text = annotated_parsing.reconstruct_story_text
validate_sentence_reconstruction = annotated_parsing.validate_sentence_reconstruction


# ===========================================================================
# 1a. Schema validation
# ===========================================================================


class TestSchemaValidation:
    """Validate the strict annotated schema with additionalProperties: false."""

    def test_valid_payload_passes_validation(self) -> None:
        """A well-formed fixture passes validation without error."""
        fixture = make_annotated_fixture()
        # Should not raise
        validate_annotated_response(fixture)

    def test_minimal_valid_payload_passes(self) -> None:
        """Tokens with only required fields (word + pos) pass validation."""
        fixture = make_minimal_valid_fixture()
        validate_annotated_response(fixture)

    def test_extra_property_on_token_rejected(self) -> None:
        """Token with an unknown key is rejected (additionalProperties: false)."""
        fixture = make_annotated_fixture()
        fixture["paragraphs"][0]["sentences"][0]["tokens"][0]["foo"] = "bar"
        with pytest.raises(Exception):
            validate_annotated_response(fixture)

    def test_extra_property_on_sentence_rejected(self) -> None:
        """Sentence with an extra key is rejected."""
        fixture = make_annotated_fixture()
        fixture["paragraphs"][0]["sentences"][0]["extra_key"] = True
        with pytest.raises(Exception):
            validate_annotated_response(fixture)

    def test_extra_property_on_paragraph_rejected(self) -> None:
        """Paragraph with an extra key is rejected."""
        fixture = make_annotated_fixture()
        fixture["paragraphs"][0]["title"] = "Chapter 1"
        with pytest.raises(Exception):
            validate_annotated_response(fixture)

    def test_extra_property_on_root_rejected(self) -> None:
        """Root object with an extra key is rejected."""
        fixture = make_annotated_fixture()
        fixture["metadata"] = {}
        with pytest.raises(Exception):
            validate_annotated_response(fixture)

    def test_extra_property_on_group_rejected(self) -> None:
        """Group entry with an extra key is rejected."""
        fixture = make_annotated_fixture()
        fixture["paragraphs"][0]["sentences"][0]["groups"][0]["pos"] = "VERB"
        with pytest.raises(Exception):
            validate_annotated_response(fixture)

    def test_missing_required_token_field_word_rejected(self) -> None:
        """Token missing 'word' is rejected."""
        fixture = make_annotated_fixture()
        del fixture["paragraphs"][0]["sentences"][0]["tokens"][0]["word"]
        with pytest.raises(Exception):
            validate_annotated_response(fixture)

    def test_missing_required_token_field_pos_rejected(self) -> None:
        """Token missing 'pos' is rejected."""
        fixture = make_annotated_fixture()
        del fixture["paragraphs"][0]["sentences"][0]["tokens"][0]["pos"]
        with pytest.raises(Exception):
            validate_annotated_response(fixture)

    def test_missing_required_sentence_field_rejected(self) -> None:
        """Sentence missing 'original' is rejected."""
        fixture = make_annotated_fixture()
        del fixture["paragraphs"][0]["sentences"][0]["original"]
        with pytest.raises(Exception):
            validate_annotated_response(fixture)

    def test_missing_paragraphs_rejected(self) -> None:
        """Root object missing 'paragraphs' is rejected."""
        with pytest.raises(Exception):
            validate_annotated_response({})

    def test_invalid_pos_value_rejected(self) -> None:
        """Token with pos: 'INVALID' is rejected (enum constraint)."""
        fixture = make_annotated_fixture()
        fixture["paragraphs"][0]["sentences"][0]["tokens"][0]["pos"] = "INVALID"
        with pytest.raises(Exception):
            validate_annotated_response(fixture)

    def test_optional_token_fields_omitted_ok(self) -> None:
        """Token with only word + pos (no optional fields) passes."""
        fixture = {
            "paragraphs": [
                {
                    "sentences": [
                        {
                            "original": "Hallo.",
                            "translation": "Hello.",
                            "tokens": [
                                {"word": "Hallo", "pos": "INTJ"},
                                {"word": ".", "pos": "PUNCT"},
                            ],
                            "groups": [],
                        }
                    ]
                }
            ]
        }
        validate_annotated_response(fixture)

    def test_nullable_token_fields_accept_null(self) -> None:
        """Provider-style nulls for optional token fields are accepted."""
        fixture = {
            "paragraphs": [
                {
                    "sentences": [
                        {
                            "original": "Hallo.",
                            "translation": "Hello.",
                            "tokens": [
                                {
                                    "word": "Hallo",
                                    "translation": None,
                                    "pos": "INTJ",
                                    "lemma": None,
                                    "ipa": None,
                                    "group": None,
                                    "card_id": None,
                                    "space_after": False,
                                },
                                {
                                    "word": ".",
                                    "translation": None,
                                    "pos": "PUNCT",
                                    "lemma": None,
                                    "ipa": None,
                                    "group": None,
                                    "card_id": None,
                                    "space_after": None,
                                },
                            ],
                            "groups": [],
                        }
                    ]
                }
            ]
        }
        validate_annotated_response(fixture)

    def test_provider_schema_requires_all_token_keys(self) -> None:
        """OpenAI strict mode needs every token field listed in required."""
        token_schema = (
            ANNOTATED_STORY_SCHEMA["properties"]["paragraphs"]["items"]["properties"]["sentences"]
            ["items"]["properties"]["tokens"]["items"]
        )
        assert token_schema["required"] == [
            "word",
            "translation",
            "pos",
            "lemma",
            "ipa",
            "group",
            "card_id",
            "space_after",
        ]

    def test_empty_groups_array_valid(self) -> None:
        """Sentence with groups: [] passes validation."""
        fixture = make_minimal_valid_fixture()
        assert fixture["paragraphs"][0]["sentences"][0]["groups"] == []
        validate_annotated_response(fixture)


# ===========================================================================
# 1b. Plain-text reconstruction
# ===========================================================================


class TestReconstruction:
    """Test reconstruction of plain text from annotated tokens."""

    def test_reconstruct_simple_sentence(self) -> None:
        """Tokens joined with spaces produce correct sentence text."""
        tokens = [
            {"word": "Er", "pos": "PRON"},
            {"word": "steht", "pos": "VERB", "space_after": False},
            {"word": ".", "pos": "PUNCT"},
        ]
        assert reconstruct_sentence_text(tokens) == "Er steht."

    def test_reconstruct_punctuation_no_space(self) -> None:
        """space_after: false before punctuation prevents space insertion."""
        tokens = [
            {"word": "Tag", "pos": "NOUN", "space_after": False},
            {"word": ".", "pos": "PUNCT"},
        ]
        assert reconstruct_sentence_text(tokens) == "Tag."

    def test_reconstruct_default_space_after(self) -> None:
        """When space_after is omitted, it defaults to true."""
        tokens = [
            {"word": "Die", "pos": "DET"},
            {"word": "Sonne", "pos": "NOUN"},
        ]
        # No space_after field → treated as True → space between tokens
        assert reconstruct_sentence_text(tokens) == "Die Sonne"

    def test_reconstruct_full_story(self) -> None:
        """reconstruct_story_text joins paragraphs with double newline."""
        fixture = make_annotated_fixture()
        text = reconstruct_story_text(fixture)
        # Should contain paragraph break
        assert "\n\n" in text
        # Should contain text from both paragraphs
        assert "Er steht" in text
        assert "guter Tag" in text

    def test_reconstruct_preserves_paragraph_breaks(self) -> None:
        """Multi-paragraph fixture has paragraph separator in output."""
        fixture = make_annotated_fixture()
        text = reconstruct_story_text(fixture)
        paragraphs = text.split("\n\n")
        assert len(paragraphs) == 2

    def test_sentence_reconstruction_matches_original(self) -> None:
        """Well-formed fixture: reconstruction matches sentence.original."""
        fixture = make_annotated_fixture()
        for para in fixture["paragraphs"]:
            for sentence in para["sentences"]:
                reconstructed = reconstruct_sentence_text(sentence["tokens"])
                assert reconstructed.strip() == sentence["original"].strip()

    def test_sentence_reconstruction_mismatch_detected(self) -> None:
        """Broken sentence: validate_sentence_reconstruction returns False."""
        fixture = make_degraded_fixture()
        bad_sentence = fixture["paragraphs"][0]["sentences"][1]
        assert validate_sentence_reconstruction(bad_sentence) is False

    def test_sentence_reconstruction_match_detected(self) -> None:
        """Good sentence: validate_sentence_reconstruction returns True."""
        fixture = make_annotated_fixture()
        good_sentence = fixture["paragraphs"][0]["sentences"][0]
        assert validate_sentence_reconstruction(good_sentence) is True


# ===========================================================================
# 1c. Per-sentence marking
# ===========================================================================


class TestSentenceMarking:
    """Test mark_sentences() which adds _interactive to each sentence."""

    def test_mark_sentences_interactive_or_degraded(self) -> None:
        """mark_sentences keeps token rendering when only reconstruction drifts."""
        fixture = make_degraded_fixture()
        marked = mark_sentences(fixture)

        # Sentence 0 (paragraph 0) should be interactive (tokens match original)
        s0 = marked["paragraphs"][0]["sentences"][0]
        assert s0["_interactive"] is True
        assert s0["_reconstruction_ok"] is True

        # Sentence 1 (paragraph 0) should still be interactive, but flagged
        s1 = marked["paragraphs"][0]["sentences"][1]
        assert s1["_interactive"] is True
        assert s1["_reconstruction_ok"] is False

        # Sentence 0 (paragraph 1) should be interactive
        s2 = marked["paragraphs"][1]["sentences"][0]
        assert s2["_interactive"] is True
        assert s2["_reconstruction_ok"] is True

    def test_mismatch_sentence_does_not_affect_neighbors(self) -> None:
        """In a story with one broken sentence, neighbors remain interactive."""
        fixture = make_degraded_fixture()
        marked = mark_sentences(fixture)

        interactive_flags = []
        reconstruction_flags = []
        for para in marked["paragraphs"]:
            for s in para["sentences"]:
                interactive_flags.append(s["_interactive"])
                reconstruction_flags.append(s["_reconstruction_ok"])

        assert interactive_flags == [True, True, True]
        assert reconstruction_flags == [True, False, True]

    def test_all_good_sentences_are_interactive(self) -> None:
        """When all sentences are well-formed, all are marked interactive."""
        fixture = make_annotated_fixture()
        marked = mark_sentences(fixture)

        for para in marked["paragraphs"]:
            for s in para["sentences"]:
                assert s["_interactive"] is True
                assert s["_reconstruction_ok"] is True

    def test_reconstruction_tolerates_unicode_and_whitespace_normalization(self) -> None:
        """Unicode composition and NBSP differences should not degrade a sentence."""
        sentence = {
            "original": "Cafe\u0301\u00A0ist gut.",
            "translation": "Cafe is good.",
            "tokens": [
                {"word": "Café", "pos": "NOUN"},
                {"word": "ist", "pos": "AUX"},
                {"word": "gut", "pos": "ADJ", "space_after": False},
                {"word": ".", "pos": "PUNCT"},
            ],
            "groups": [],
        }
        assert validate_sentence_reconstruction(sentence) is True

    def test_sentence_with_no_tokens_is_not_interactive(self) -> None:
        fixture = copy.deepcopy(make_annotated_fixture())
        fixture["paragraphs"][0]["sentences"][0]["tokens"] = []

        marked = mark_sentences(fixture)

        sentence = marked["paragraphs"][0]["sentences"][0]
        assert sentence["_interactive"] is False
        assert sentence["_reconstruction_ok"] is False
