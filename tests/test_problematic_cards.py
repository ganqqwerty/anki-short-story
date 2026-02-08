"""Tests for problematic_cards.py — runs outside Anki via mocks in conftest.py.

What these protect against:
  - Regressions in query logic (wrong SQL, wrong date boundary)
  - Regressions in HTML generation (missing fields, broken escaping)
  - Crashes on edge cases (deleted cards, empty fields)

What they DON'T protect against (needs manual verification after Anki updates):
  - Hook name changes          → check gui_hooks.py in Anki's site-packages
  - Congrats page DOM changes  → check congrats.js in Anki's web bundle
  - revlog schema changes      → would surface as empty results inside Anki
"""

import json
from unittest.mock import MagicMock

from anki_short_story.congrats_page import build_html
from anki_short_story.problematic_cards import (
    extract_card_data,
    get_problematic_cards,
    strip_html,
)

# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _col(
    *,
    day_cutoff: int = 1_000_000,
    db_rows: list | None = None,
    cards: dict[int, tuple[int, list[str]]] | None = None,
    models: dict[int, list[str]] | None = None,
):
    """Build a mock collection.

    cards   – {card_id: (model_id, [field_values])}.  Any card_id *not* in
              this dict will raise on get_card() (simulates a deleted card).
    models  – {model_id: [field_name, ...]}.  Used by col.models.get(); any
              model_id not present returns None (simulates a deleted note type).
    db_rows – what db.all() returns.  Defaults to one row per card, count = 1.
    """
    if cards is None:
        cards = {}
    if models is None:
        models = {}
    if db_rows is None:
        db_rows = [(cid, 1) for cid in cards]

    col = MagicMock()
    col.sched.day_cutoff = day_cutoff
    col.db.all.return_value = db_rows

    def _get_card(cid):
        if cid not in cards:
            raise Exception(f"card {cid} not found")
        mid, fields = cards[cid]
        card = MagicMock()
        card.note.return_value.mid = mid
        card.note.return_value.fields = fields
        return card

    def _get_model(mid):
        if mid not in models:
            return None
        return {"flds": [{"name": name, "ord": i} for i, name in enumerate(models[mid])]}

    col.get_card = _get_card
    col.models.get = _get_model
    return col


# ---------------------------------------------------------------------------
# Reusable config / model fixtures for build_html tests
# ---------------------------------------------------------------------------
_MODEL_ID = 100
_MODEL_FIELDS = ["Front", "Def", "Sent"]
_FULL_MAPPING = {"target_word": "Front", "definition": "Def", "target_sentence": "Sent"}
_FULL_CONFIG = {"mappings": {str(_MODEL_ID): _FULL_MAPPING}}


# ---------------------------------------------------------------------------
# _strip_html
# ---------------------------------------------------------------------------


class TestStripHtml:
    def test_plain_text_unchanged(self):
        assert strip_html("hello world") == "hello world"

    def test_bold_tag(self):
        assert strip_html("<b>bold</b> text") == "bold text"

    def test_nested_tags(self):
        assert strip_html("<div><span>inner</span></div>") == "inner"

    def test_self_closing_tag(self):
        assert strip_html("before<br/>after") == "beforeafter"

    def test_img_tag_removed(self):
        assert strip_html('word <img src="x.png"> next') == "word next"

    def test_whitespace_collapsed(self):
        assert strip_html("  a   b  \n  c  ") == "a b c"

    def test_empty_string(self):
        assert strip_html("") == ""

    def test_only_tags(self):
        assert strip_html("<br><hr><img>") == ""

    def test_gt_inside_attribute(self):
        # Known limitation: the simple regex treats the first > as tag-end.
        # Verify we at least don't crash and the visible text is present.
        result = strip_html('<span title="a>b">content</span>')
        assert "content" in result


# ---------------------------------------------------------------------------
# get_problematic_cards  –  SQL correctness
# ---------------------------------------------------------------------------


class TestGetProblematicCards:
    def test_today_boundary_calculation(self):
        """today_start_ms must equal (day_cutoff - 86400) * 1000."""
        col = _col(day_cutoff=1_000_000)
        get_problematic_cards(col)
        # db.all is called as db.all(sql, today_start_ms)
        _, today_start_ms = col.db.all.call_args[0]
        assert today_start_ms == (1_000_000 - 86400) * 1000

    def test_filters_ease_1_only(self):
        col = _col()
        get_problematic_cards(col)
        sql = col.db.all.call_args[0][0]
        assert "ease = 1" in sql

    def test_excludes_resched_type(self):
        col = _col()
        get_problematic_cards(col)
        sql = col.db.all.call_args[0][0]
        assert "type != 4" in sql

    def test_ordered_descending(self):
        col = _col()
        get_problematic_cards(col)
        sql = col.db.all.call_args[0][0].upper()
        assert "ORDER BY" in sql
        assert sql.index("ORDER BY") < sql.index("DESC")

    def test_limited_to_10(self):
        col = _col()
        get_problematic_cards(col)
        sql = col.db.all.call_args[0][0].upper()
        assert "LIMIT 10" in sql

    def test_returns_db_rows_verbatim(self):
        col = _col(db_rows=[(111, 5), (222, 2)])
        assert get_problematic_cards(col) == [(111, 5), (222, 2)]


# ---------------------------------------------------------------------------
# build_html  –  end-to-end output
# ---------------------------------------------------------------------------


class TestBuildHtml:
    """Core rendering logic — every test uses a fully-configured note type."""

    def test_none_when_no_problematic_cards(self):
        assert build_html(_col(db_rows=[]), _FULL_CONFIG) is None

    def test_contains_word_fields(self):
        col = _col(
            cards={1: (_MODEL_ID, ["apple", "d1", "s1"]),
                   2: (_MODEL_ID, ["banana", "d2", "s2"])},
            models={_MODEL_ID: _MODEL_FIELDS},
        )
        html = build_html(col, _FULL_CONFIG)
        assert "apple" in html
        assert "banana" in html

    def test_contains_again_count(self):
        col = _col(
            cards={1: (_MODEL_ID, ["x", "d", "s"])},
            models={_MODEL_ID: _MODEL_FIELDS},
            db_rows=[(1, 7)],
        )
        html = build_html(col, _FULL_CONFIG)
        assert "7" in html

    def test_strips_html_from_card_fields(self):
        col = _col(
            cards={1: (_MODEL_ID, ["<b>bold word</b>", "d", "s"])},
            models={_MODEL_ID: _MODEL_FIELDS},
        )
        html = build_html(col, _FULL_CONFIG)
        assert "<b>bold word</b>" not in html
        assert "bold word" in html

    def test_deleted_card_is_skipped(self):
        # card 999 is not in cards dict → get_card raises → skipped
        col = _col(
            cards={1: (_MODEL_ID, ["kept", "d", "s"])},
            models={_MODEL_ID: _MODEL_FIELDS},
            db_rows=[(1, 1), (999, 3)],
        )
        html = build_html(col, _FULL_CONFIG)
        assert "kept" in html

    def test_all_cards_deleted_shows_instruction(self):
        """Problematic cards exist in revlog but can't be retrieved → show instruction."""
        html = build_html(_col(cards={}, db_rows=[(999, 1)]), _FULL_CONFIG)
        assert html is not None
        assert "not configured yet" in html
        assert "Tools → Add-ons" in html

    def test_empty_field_shows_placeholder(self):
        col = _col(
            cards={1: (_MODEL_ID, ["", "d", "s"])},
            models={_MODEL_ID: _MODEL_FIELDS},
        )
        html = build_html(col, _FULL_CONFIG)
        assert "(empty)" in html

    def test_again_marker_present(self):
        col = _col(
            cards={1: (_MODEL_ID, ["word", "d", "s"])},
            models={_MODEL_ID: _MODEL_FIELDS},
            db_rows=[(1, 3)],
        )
        html = build_html(col, _FULL_CONFIG)
        assert "&times;" in html  # the × character entity
        assert "3" in html

    def test_output_survives_json_dumps(self):
        """HTML will be embedded in JS via json.dumps — must not crash."""
        col = _col(
            cards={1: (_MODEL_ID, ['quotes " and \' and \\ and <b>tags</b>', "d", "s"])},
            models={_MODEL_ID: _MODEL_FIELDS},
        )
        html = build_html(col, _FULL_CONFIG)
        assert html is not None
        json.dumps(html)  # raises on invalid surrogates etc.


# ---------------------------------------------------------------------------
# build_html  –  config / field-mapping logic
# ---------------------------------------------------------------------------


class TestBuildHtmlWithConfig:
    """Exercises the config-reading, field-resolution, and skip logic."""

    def _one_card(self, mid=_MODEL_ID, fields=None):
        """Helper: col with a single card (cid=1) and matching model."""
        if fields is None:
            fields = ["word", "def", "sent"]
        return _col(
            cards={1: (mid, fields)},
            models={mid: _MODEL_FIELDS},
        )

    # --- config absent or empty -----------------------------------------------

    def test_none_config_shows_instruction(self):
        """config=None → no mappings → show instruction message."""
        html = build_html(self._one_card(), None)
        assert html is not None
        assert "not configured yet" in html
        assert "Tools → Add-ons" in html

    def test_empty_mappings_shows_instruction(self):
        """Empty mappings dict → show instruction message."""
        html = build_html(self._one_card(), {"mappings": {}})
        assert html is not None
        assert "not configured yet" in html
        assert "Tools → Add-ons" in html

    # --- unconfigured / configured note types ---------------------------------

    def test_unconfigured_mid_shows_instruction(self):
        """Card's mid (100) not in mappings → show instruction."""
        config = {"mappings": {"999": _FULL_MAPPING}}
        html = build_html(self._one_card(), config)
        assert html is not None
        assert "not configured yet" in html
        assert "Tools → Add-ons" in html

    def test_configured_mid_rendered(self):
        """Card's mid is in mappings → all three fields appear."""
        html = build_html(self._one_card(), _FULL_CONFIG)
        assert html is not None
        assert "word" in html
        assert "def" in html
        assert "sent" in html

    # --- incomplete / stale mappings ------------------------------------------

    def test_partial_mapping_shows_instruction(self):
        """Mapping missing target_sentence → show instruction."""
        config = {"mappings": {str(_MODEL_ID): {"target_word": "Front", "definition": "Def"}}}
        html = build_html(self._one_card(), config)
        assert html is not None
        assert "not configured yet" in html
        assert "Tools → Add-ons" in html

    def test_field_name_missing_from_model_shows_instruction(self):
        """Mapping references a field name that no longer exists → show instruction."""
        config = {"mappings": {str(_MODEL_ID): {
            "target_word": "Nonexistent", "definition": "Def", "target_sentence": "Sent",
        }}}
        html = build_html(self._one_card(), config)
        assert html is not None
        assert "not configured yet" in html
        assert "Tools → Add-ons" in html

    # --- mixed note types -----------------------------------------------------

    def test_mixed_configured_unconfigured(self):
        """Two cards: mid 100 configured, mid 200 not. Only 100 appears."""
        col = _col(
            cards={
                1: (_MODEL_ID, ["visible", "d1", "s1"]),
                2: (200, ["hidden", "d2", "s2"]),
            },
            models={_MODEL_ID: _MODEL_FIELDS, 200: ["A", "B", "C"]},
        )
        html = build_html(col, _FULL_CONFIG)
        assert html is not None
        assert "visible" in html
        assert "hidden" not in html

    # --- HTML structure -------------------------------------------------------

    def test_word_displayed_in_tag_format(self):
        """New interactive format: word shown as tag, def as tooltip."""
        html = build_html(self._one_card(), _FULL_CONFIG)
        assert "word-tag" in html  # Tag class for styling
        assert 'title="def"' in html  # Definition as tooltip

    def test_empty_definition_placeholder(self):
        """Empty definition field → "(empty)" next to Def: label."""
        col = self._one_card(fields=["word", "", "sent"])
        html = build_html(col, _FULL_CONFIG)
        assert "(empty)" in html

    # --- model lookup failure -------------------------------------------------

    def test_model_returns_none_shows_instruction(self):
        """col.models.get returns None (model deleted) → show instruction."""
        col = _col(
            cards={1: (999, ["w", "d", "s"])},
            models={},  # no model 999
        )
        config = {"mappings": {"999": _FULL_MAPPING}}
        html = build_html(col, config)
        assert html is not None
        assert "not configured yet" in html
        assert "Tools → Add-ons" in html


# ---------------------------------------------------------------------------
# extract_card_data — data extraction for LLM prompts
# ---------------------------------------------------------------------------


class TestExtractCardData:
    """Tests for extract_card_data — used by both build_html and LLM prompt builder."""

    def test_extract_card_data_basic(self):
        col = _col(
            cards={1: (_MODEL_ID, ["word1", "def1", "sent1"])},
            models={_MODEL_ID: _MODEL_FIELDS},
            db_rows=[(1, 3)],
        )
        data = extract_card_data(col, _FULL_CONFIG)
        assert len(data) == 1
        assert data[0]["word"] == "word1"
        assert data[0]["definition"] == "def1"
        assert data[0]["sentence"] == "sent1"
        assert data[0]["again_count"] == "3"

    def test_extract_card_data_skips_unconfigured(self):
        col = _col(
            cards={1: (_MODEL_ID, ["word", "def", "sent"])},
            models={_MODEL_ID: _MODEL_FIELDS},
        )
        data = extract_card_data(col, {"mappings": {}})  # no mapping for _MODEL_ID
        assert data == []

    def test_extract_card_data_multiple_cards(self):
        col = _col(
            cards={
                1: (_MODEL_ID, ["w1", "d1", "s1"]),
                2: (_MODEL_ID, ["w2", "d2", "s2"]),
            },
            models={_MODEL_ID: _MODEL_FIELDS},
            db_rows=[(1, 1), (2, 5)],
        )
        data = extract_card_data(col, _FULL_CONFIG)
        assert len(data) == 2
        assert data[0]["word"] == "w1"
        assert data[1]["word"] == "w2"
        assert data[1]["again_count"] == "5"

    def test_extract_card_data_strips_html(self):
        col = _col(
            cards={1: (_MODEL_ID, ["<b>word</b>", "<i>def</i>", "<br>sent"])},
            models={_MODEL_ID: _MODEL_FIELDS},
        )
        data = extract_card_data(col, _FULL_CONFIG)
        assert len(data) == 1
        assert data[0]["word"] == "word"
        assert data[0]["definition"] == "def"
        assert data[0]["sentence"] == "sent"

    def test_extract_card_data_empty_field(self):
        col = _col(
            cards={1: (_MODEL_ID, ["", "def", "sent"])},
            models={_MODEL_ID: _MODEL_FIELDS},
        )
        data = extract_card_data(col, _FULL_CONFIG)
        assert len(data) == 1
        assert data[0]["word"] == "(empty)"

    def test_extract_card_data_includes_card_id(self):
        """Each card data dict should include the card_id for filtering."""
        col = _col(
            cards={42: (_MODEL_ID, ["word", "def", "sent"])},
            models={_MODEL_ID: _MODEL_FIELDS},
            db_rows=[(42, 1)],
        )
        data = extract_card_data(col, _FULL_CONFIG)
        assert len(data) == 1
        assert data[0]["card_id"] == 42


# ---------------------------------------------------------------------------
# build_html — interactive UI elements
# ---------------------------------------------------------------------------


class TestBuildHtmlInteractive:
    """Tests for interactive congrats page features."""

    def _one_card(self, mid=_MODEL_ID, fields=None, cid=1):
        """Helper: col with a single card and matching model."""
        if fields is None:
            fields = ["word", "def", "sent"]
        return _col(
            cards={cid: (mid, fields)},
            models={mid: _MODEL_FIELDS},
            db_rows=[(cid, 1)],
        )

    def test_contains_cards_json_data(self):
        """HTML should contain a JSON script block with card data."""
        col = self._one_card(cid=123)
        html = build_html(col, _FULL_CONFIG)
        assert 'id="card-data"' in html
        assert "card_id" in html
        # Verify it's valid JSON by checking the card_id appears
        assert "123" in html

    def test_contains_word_tag_class(self):
        """HTML should use word-tag class for interactive styling."""
        col = self._one_card()
        html = build_html(col, _FULL_CONFIG)
        assert "word-tag" in html

    def test_contains_data_card_id_attribute(self):
        """Each word tag should have a data-card-id attribute."""
        col = self._one_card(cid=456)
        html = build_html(col, _FULL_CONFIG)
        assert 'data-card-id="456"' in html

    def test_contains_remove_button(self):
        """Each word tag should have an X button for removal."""
        col = self._one_card()
        html = build_html(col, _FULL_CONFIG)
        assert "removeCard" in html
        assert "&times;" in html

    def test_contains_open_browser_handler(self):
        """Clicking a word should trigger openBrowser."""
        col = self._one_card()
        html = build_html(col, _FULL_CONFIG)
        assert "openBrowser" in html

    def test_contains_generate_story_button(self):
        """HTML should have a Generate Story button."""
        col = self._one_card()
        html = build_html(col, _FULL_CONFIG)
        assert "Generate Story" in html
        assert "generateStory" in html

    def test_contains_story_status_element(self):
        """HTML should have a story-status element for loading indicator."""
        col = self._one_card()
        html = build_html(col, _FULL_CONFIG)
        assert 'id="story-status"' in html

    def test_definition_in_title_attribute(self):
        """Word tag should show definition as tooltip via title attribute."""
        col = self._one_card(fields=["myword", "mydef", "mysent"])
        html = build_html(col, _FULL_CONFIG)
        assert 'title="mydef"' in html

    def test_multiple_cards_each_have_unique_card_id(self):
        """Multiple cards should each have their own data-card-id."""
        col = _col(
            cards={
                10: (_MODEL_ID, ["w1", "d1", "s1"]),
                20: (_MODEL_ID, ["w2", "d2", "s2"]),
            },
            models={_MODEL_ID: _MODEL_FIELDS},
            db_rows=[(10, 1), (20, 2)],
        )
        html = build_html(col, _FULL_CONFIG)
        assert 'data-card-id="10"' in html
        assert 'data-card-id="20"' in html
