"""Tests for lenient annotated-response validation and salvage."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from e2e.fixtures.annotated_story import make_annotated_fixture, make_degraded_fixture

annotated_validation = pytest.importorskip(
    "anki_short_story.annotated_validation",
    reason="annotated validation implementation not yet available",
)

sanitize_annotated_response = annotated_validation.sanitize_annotated_response


class TestSanitizeAnnotatedResponse:
    def test_valid_payload_remains_salvageable(self) -> None:
        fixture = make_annotated_fixture()
        sanitized, report = sanitize_annotated_response(fixture)

        assert sanitized is not None
        assert sanitized["paragraphs"][0]["sentences"][0]["original"] == fixture["paragraphs"][0]["sentences"][0]["original"]
        assert sanitized["paragraphs"][0]["sentences"][0]["tokens"][0]["word"] == fixture["paragraphs"][0]["sentences"][0]["tokens"][0]["word"]
        assert report.strict_schema_ok is True
        assert report.salvageable is True
        assert report.issue_count == 0

    def test_token_with_invalid_pos_is_salvaged(self) -> None:
        fixture = make_annotated_fixture()
        fixture["paragraphs"][0]["sentences"][0]["tokens"][1]["pos"] = "BROKEN"

        sanitized, report = sanitize_annotated_response(fixture)

        assert sanitized is not None
        token = sanitized["paragraphs"][0]["sentences"][0]["tokens"][1]
        assert token["pos"] == "X"
        assert report.strict_schema_ok is False
        assert any(issue.path.endswith(".pos") for issue in report.issues)

    def test_invalid_token_is_dropped_but_sentence_survives(self) -> None:
        fixture = make_annotated_fixture()
        fixture["paragraphs"][0]["sentences"][0]["tokens"][1] = {"pos": "VERB"}

        sanitized, report = sanitize_annotated_response(fixture)

        assert sanitized is not None
        tokens = sanitized["paragraphs"][0]["sentences"][0]["tokens"]
        assert all(tok["word"] != "" for tok in tokens)
        assert report.dropped_tokens == 1
        assert report.sentence_count >= 1

    def test_sentence_with_no_salvageable_tokens_and_no_original_is_dropped(self) -> None:
        fixture = make_annotated_fixture()
        fixture["paragraphs"][0]["sentences"][0]["original"] = None
        fixture["paragraphs"][0]["sentences"][0]["tokens"] = [{"pos": "VERB"}]

        sanitized, report = sanitize_annotated_response(fixture)

        assert sanitized is not None
        assert report.dropped_sentences == 1

    def test_non_array_paragraphs_is_unsalvageable(self) -> None:
        sanitized, report = sanitize_annotated_response({"paragraphs": "bad"})

        assert sanitized is None
        assert report.salvageable is False
        assert report.issue_count > 0

    def test_typo_sentence_still_salvages_tokens(self) -> None:
        fixture = make_degraded_fixture()

        sanitized, report = sanitize_annotated_response(fixture)

        assert sanitized is not None
        assert sanitized["paragraphs"][0]["sentences"][1]["tokens"][1]["word"] == "Sone"
        assert report.salvageable is True
