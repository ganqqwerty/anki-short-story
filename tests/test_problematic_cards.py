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

from anki_short_story.problematic_cards import (
    _strip_html,
    build_html,
    get_problematic_cards,
)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _col(
    *,
    day_cutoff: int = 1_000_000,
    db_rows: list | None = None,
    cards: dict[int, str] | None = None,
):
    """Build a mock collection.

    cards   – {card_id: first_field_value}.  Any card_id *not* in this dict
              will raise on get_card() (simulates a deleted card).
    db_rows – what db.all() returns.  Defaults to one row per card, count = 1.
    """
    if cards is None:
        cards = {}
    if db_rows is None:
        db_rows = [(cid, 1) for cid in cards]

    col = MagicMock()
    col.sched.day_cutoff = day_cutoff
    col.db.all.return_value = db_rows

    def _get_card(cid):
        if cid not in cards:
            raise Exception(f"card {cid} not found")
        card = MagicMock()
        card.note.return_value.fields = [cards[cid]]
        return card

    col.get_card = _get_card
    return col


# ---------------------------------------------------------------------------
# _strip_html
# ---------------------------------------------------------------------------


class TestStripHtml:
    def test_plain_text_unchanged(self):
        assert _strip_html("hello world") == "hello world"

    def test_bold_tag(self):
        assert _strip_html("<b>bold</b> text") == "bold text"

    def test_nested_tags(self):
        assert _strip_html("<div><span>inner</span></div>") == "inner"

    def test_self_closing_tag(self):
        assert _strip_html("before<br/>after") == "beforeafter"

    def test_img_tag_removed(self):
        assert _strip_html('word <img src="x.png"> next') == "word next"

    def test_whitespace_collapsed(self):
        assert _strip_html("  a   b  \n  c  ") == "a b c"

    def test_empty_string(self):
        assert _strip_html("") == ""

    def test_only_tags(self):
        assert _strip_html("<br><hr><img>") == ""

    def test_gt_inside_attribute(self):
        # Known limitation: the simple regex treats the first > as tag-end.
        # Verify we at least don't crash and the visible text is present.
        result = _strip_html('<span title="a>b">content</span>')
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
    def test_none_when_no_problematic_cards(self):
        assert build_html(_col(db_rows=[])) is None

    def test_contains_first_fields(self):
        html = build_html(_col(cards={1: "apple", 2: "banana"}))
        assert "apple" in html
        assert "banana" in html

    def test_contains_again_count(self):
        html = build_html(_col(cards={1: "x"}, db_rows=[(1, 7)]))
        assert "7" in html

    def test_strips_html_from_card_fields(self):
        html = build_html(_col(cards={1: "<b>bold word</b>"}))
        assert "<b>bold word</b>" not in html
        assert "bold word" in html

    def test_deleted_card_is_skipped(self):
        # card 999 is not in cards dict → get_card raises → skipped
        html = build_html(_col(cards={1: "kept"}, db_rows=[(1, 1), (999, 3)]))
        assert "kept" in html

    def test_all_cards_deleted_returns_none(self):
        assert build_html(_col(cards={}, db_rows=[(999, 1)])) is None

    def test_empty_field_shows_placeholder(self):
        html = build_html(_col(cards={1: ""}))
        assert "(empty)" in html

    def test_again_marker_present(self):
        html = build_html(_col(cards={1: "word"}, db_rows=[(1, 3)]))
        assert "&times;" in html  # the × character entity
        assert "3" in html

    def test_output_survives_json_dumps(self):
        """HTML will be embedded in JS via json.dumps — must not crash."""
        html = build_html(_col(cards={1: "quotes \" and ' and \\ and <b>tags</b>"}))
        assert html is not None
        json.dumps(html)  # raises on invalid surrogates etc.
