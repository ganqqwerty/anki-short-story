"""Tests for db_helpers.py — Anki Collection API wrappers.

These tests serve as a living contract for the col API surface used by
the add-on. If Anki upgrades and breaks these, the exact API change is
immediately visible.

Tests run outside Anki via mocks in conftest.py.
"""

from unittest.mock import MagicMock

import pytest

from anki_short_story.db_helpers import (
    get_all_decks,
    get_all_models,
    get_current_deck_id,
    get_deck_name,
    get_model_fields,
    is_review_session_finished,
)


def _make_col():
    """Return a mock Collection with realistic structure."""
    col = MagicMock()

    # Models
    nt1 = MagicMock()
    nt1.id = 100
    nt1.name = "Basic"
    nt2 = MagicMock()
    nt2.id = 200
    nt2.name = "Cloze"
    col.models.all_names_and_ids.return_value = [nt1, nt2]

    def _models_get(model_id):
        if model_id == 100:
            return {"flds": [{"name": "Front"}, {"name": "Back"}]}
        if model_id == 200:
            return {"flds": [{"name": "Text"}, {"name": "Extra"}]}
        return None

    col.models.get.side_effect = _models_get

    # Decks
    d1 = MagicMock()
    d1.id = 1
    d1.name = "Default"
    d2 = MagicMock()
    d2.id = 42
    d2.name = "German"
    col.decks.all_names_and_ids.return_value = [d1, d2]
    col.decks.get_current_id.return_value = 42
    col.decks.name.side_effect = lambda did: {1: "Default", 42: "German"}.get(did, "Unknown")

    # Sched
    col.sched._is_finished.return_value = False

    return col


# ---------------------------------------------------------------------------
# get_all_models
# ---------------------------------------------------------------------------

class TestGetAllModels:

    def test_returns_id_name_pairs(self):
        col = _make_col()
        result = get_all_models(col)
        assert (100, "Basic") in result
        assert (200, "Cloze") in result

    def test_sorted_by_name(self):
        col = _make_col()
        result = get_all_models(col)
        names = [name for _, name in result]
        assert names == sorted(names, key=str.lower)


# ---------------------------------------------------------------------------
# get_model_fields
# ---------------------------------------------------------------------------

class TestGetModelFields:

    def test_returns_field_names(self):
        col = _make_col()
        fields = get_model_fields(col, 100)
        assert fields == ["Front", "Back"]

    def test_cloze_fields(self):
        col = _make_col()
        fields = get_model_fields(col, 200)
        assert fields == ["Text", "Extra"]

    def test_raises_key_error_for_unknown_model(self):
        col = _make_col()
        with pytest.raises(KeyError):
            get_model_fields(col, 9999)


# ---------------------------------------------------------------------------
# get_all_decks
# ---------------------------------------------------------------------------

class TestGetAllDecks:

    def test_returns_id_name_pairs(self):
        col = _make_col()
        result = get_all_decks(col)
        assert (1, "Default") in result
        assert (42, "German") in result

    def test_sorted_by_name(self):
        col = _make_col()
        result = get_all_decks(col)
        names = [name for _, name in result]
        assert names == sorted(names, key=str.lower)


# ---------------------------------------------------------------------------
# get_current_deck_id
# ---------------------------------------------------------------------------

class TestGetCurrentDeckId:

    def test_returns_current_deck_id(self):
        col = _make_col()
        deck_id = get_current_deck_id(col)
        assert deck_id == 42


# ---------------------------------------------------------------------------
# get_deck_name
# ---------------------------------------------------------------------------

class TestGetDeckName:

    def test_returns_name_for_valid_id(self):
        col = _make_col()
        assert get_deck_name(col, 42) == "German"
        assert get_deck_name(col, 1) == "Default"

    def test_none_returns_all_decks(self):
        col = _make_col()
        assert get_deck_name(col, None) == "All Decks"


# ---------------------------------------------------------------------------
# is_review_session_finished
# ---------------------------------------------------------------------------

class TestIsReviewSessionFinished:

    def test_returns_false_when_not_finished(self):
        col = _make_col()
        col.sched._is_finished.return_value = False
        assert is_review_session_finished(col) is False

    def test_returns_true_when_finished(self):
        col = _make_col()
        col.sched._is_finished.return_value = True
        assert is_review_session_finished(col) is True
