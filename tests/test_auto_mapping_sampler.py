"""Tests for auto_mapping.sampler — sample card fetching."""

from typing import Union
from unittest.mock import MagicMock

from anki_short_story.settings.auto_mapping.sampler import cap, fetch_sample_cards

# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _col(
    *,
    models: Union[dict[int, tuple[str, list[str]]], None] = None,
    notes: Union[dict[int, tuple[int, list[str]]], None] = None,
):
    """Build a mock collection for sampler tests.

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
# cap
# ---------------------------------------------------------------------------

class TestCap:
    def test_short_string_unchanged(self):
        assert cap("hello") == "hello"

    def test_long_string_truncated(self):
        long = "x" * 200
        result = cap(long)
        assert len(result) == 100

    def test_exact_length(self):
        exact = "y" * 100
        assert cap(exact) == exact


# ---------------------------------------------------------------------------
# fetch_sample_cards
# ---------------------------------------------------------------------------

class TestFetchSampleCards:
    def test_returns_field_values(self):
        col = _col(
            models={100: ("German", ["Word", "Def", "Sent"])},
            notes={1: (100, ["hallo", "hello", "Hallo Welt"])},
        )
        samples = fetch_sample_cards(col, 100, ["Word", "Def", "Sent"])
        assert len(samples) == 1
        assert samples[0]["Word"] == "hallo"
        assert samples[0]["Def"] == "hello"
        assert samples[0]["Sent"] == "Hallo Welt"

    def test_returns_empty_for_no_notes(self):
        col = _col(
            models={100: ("German", ["Word", "Def", "Sent"])},
            notes={},
        )
        samples = fetch_sample_cards(col, 100, ["Word", "Def", "Sent"])
        assert samples == []

    def test_limits_to_2_cards(self):
        col = _col(
            models={100: ("German", ["Word", "Def", "Sent"])},
            notes={
                1: (100, ["a", "b", "c"]),
                2: (100, ["d", "e", "f"]),
                3: (100, ["g", "h", "i"]),
            },
        )
        samples = fetch_sample_cards(col, 100, ["Word", "Def", "Sent"], limit=2)
        assert len(samples) == 2

    def test_strips_html(self):
        col = _col(
            models={100: ("German", ["Word"])},
            notes={1: (100, ["<b>bold</b> word"])},
        )
        samples = fetch_sample_cards(col, 100, ["Word"])
        assert samples[0]["Word"] == "bold word"

    def test_truncates_at_100_chars(self):
        long_value = "x" * 200
        col = _col(
            models={100: ("German", ["Word"])},
            notes={1: (100, [long_value])},
        )
        samples = fetch_sample_cards(col, 100, ["Word"])
        assert len(samples[0]["Word"]) == 100


class TestFetchSampleCardsEdgeCases:
    """Test edge cases and error paths in fetch_sample_cards."""

    def test_empty_result_when_no_notes_found(self):
        """Should return empty list when note type has no notes."""
        col = _col(
            models={100: ("Empty", ["Field1"])},
            notes={},  # No notes
        )
        samples = fetch_sample_cards(col, 100, ["Field1"])
        assert samples == []

    def test_handles_missing_fields_gracefully(self):
        """Should handle case where requested fields don't exist in notes."""
        col = _col(
            models={100: ("Test", ["Field1", "Field2"])},
            notes={1: (100, ["value1", "value2"])},
        )
        # Request a field that doesn't exist in the field list
        samples = fetch_sample_cards(col, 100, ["Field1", "Field2", "NonExistent"])
        # Should still work for existing fields
        assert len(samples) == 1
        assert "Field1" in samples[0]

    def test_boundary_limit_zero(self):
        """Should handle limit=0 (though not a typical use case)."""
        col = _col(
            models={100: ("Test", ["Field"])},
            notes={1: (100, ["value"])},
        )
        samples = fetch_sample_cards(col, 100, ["Field"], limit=0)
        assert samples == []

    def test_boundary_limit_one(self):
        """Should correctly handle limit=1."""
        col = _col(
            models={100: ("Test", ["Field"])},
            notes={
                1: (100, ["first"]),
                2: (100, ["second"]),
            },
        )
        samples = fetch_sample_cards(col, 100, ["Field"], limit=1)
        assert len(samples) == 1
