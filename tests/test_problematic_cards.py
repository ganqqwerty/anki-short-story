"""Tests for problematic_cards.py utility functions.

Tests run outside Anki via mocks in conftest.py.

What these protect against:
  - Regressions in HTML stripping (strip_html)
  - Field extraction logic edge cases

Card *selection* SQL is tested in test_card_strategies.py.
"""

from anki_short_story.problematic_cards import strip_html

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


