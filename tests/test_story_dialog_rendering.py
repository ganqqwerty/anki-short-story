"""Tests for story generator template rendering — clickable words flag and view modes.

NOTE: These tests verify Jinja2 template rendering which has been replaced by
Svelte components. The equivalent tests are in story_ui/tests/. These are kept
temporarily for reference and will be removed in the cleanup phase.
"""

import pytest

pytestmark = pytest.mark.skip(reason="Migrated to Svelte component tests in story_ui/tests/")

from anki_short_story.templates import render_template, safe_json_for_html

_SAMPLE_CARDS = [
    {
        "card_id": 1,
        "word": "Hund",
        "definition": "dog, a domesticated carnivorous mammal",
        "sentence": "Der Hund läuft im Park.",
        "again_count": 3,
    },
    {
        "card_id": 2,
        "word": "Katze",
        "definition": "cat",
        "sentence": "Die Katze schläft auf dem Sofa.",
        "again_count": 5,
    },
]


def _render_with_clickable(clickable_words: str) -> str:
    """Render story_generator.html with minimal context and given clickable_words flag."""
    cards = [{"card_id": 1, "word": "Hund", "definition": "dog", "again_count": 3}]
    return render_template(
        "story/story_generator.html",
        cards=cards,
        cards_json=safe_json_for_html(cards),
        tweaks=[],
        tweaks_json=safe_json_for_html([]),
        tts_configured="false",
        fsrs_enabled=False,
        selected_strategy="most_fails",
        selected_days_back=0,
        selected_suspended="exclude",
        clickable_words=clickable_words,
    )


def _render_with_view_mode(mode: str) -> str:
    """Render story_generator.html with a given card_view_mode."""
    return render_template(
        "story/story_generator.html",
        cards=_SAMPLE_CARDS,
        cards_json=safe_json_for_html(_SAMPLE_CARDS),
        tweaks=[],
        tweaks_json=safe_json_for_html([]),
        tts_configured="false",
        fsrs_enabled=False,
        selected_strategy="most_fails",
        selected_days_back=0,
        selected_suspended="exclude",
        selected_limit=10,
        clickable_words="true",
        card_view_mode=mode,
    )


class TestStoryGeneratorHighlighting:
    def test_highlight_flag_true_renders_js_variable(self) -> None:
        html = _render_with_clickable("true")
        assert "window.clickableWords = true" in html

    def test_highlight_flag_false_renders_js_variable(self) -> None:
        html = _render_with_clickable("false")
        assert "window.clickableWords = false" in html

    def test_highlight_function_exists_in_template(self) -> None:
        html = _render_with_clickable("true")
        assert "highlightWordsInStory" in html

    def test_on_story_complete_checks_flag(self) -> None:
        html = _render_with_clickable("true")
        assert "if (window.clickableWords)" in html


class TestDetailedViewModeRendering:
    """Tests for compact vs detailed card view mode rendering."""

    def test_compact_mode_renders_word_tag_pills(self) -> None:
        """Compact mode renders pill-style word tags in a flex div, no table element."""
        html = _render_with_view_mode("compact")
        assert 'class="word-tag"' in html
        assert '<table class="card-table"' not in html

    def test_detailed_mode_renders_table(self) -> None:
        """Detailed mode renders a table with headers."""
        html = _render_with_view_mode("detailed")
        assert "card-table" in html
        assert "<thead>" in html
        assert "<th>" in html
        # Should have column headers
        assert "Word" in html
        assert "Definition" in html
        assert "Sentence" in html
        assert "Fails" in html

    def test_detailed_mode_renders_all_three_fields(self) -> None:
        """Detailed mode shows word, definition, AND sentence from card data."""
        html = _render_with_view_mode("detailed")
        assert "Hund" in html
        assert "dog, a domesticated carnivorous mammal" in html
        assert "Der Hund läuft im Park." in html
        assert "Katze" in html
        assert "Die Katze schläft auf dem Sofa." in html

    def test_detailed_mode_renders_remove_button(self) -> None:
        """Each detailed row has a remove button calling removeCard."""
        html = _render_with_view_mode("detailed")
        assert "removeCard(1)" in html
        assert "removeCard(2)" in html

    def test_detailed_mode_renders_browser_link(self) -> None:
        """Each detailed row has a clickable word that opens the browser."""
        html = _render_with_view_mode("detailed")
        assert "openBrowser(1)" in html
        assert "openBrowser(2)" in html

    def test_toggle_button_present_in_compact(self) -> None:
        """Toggle button is present in compact mode."""
        html = _render_with_view_mode("compact")
        assert 'id="view-mode-btn"' in html

    def test_toggle_button_present_in_detailed(self) -> None:
        """Toggle button is present in detailed mode."""
        html = _render_with_view_mode("detailed")
        assert 'id="view-mode-btn"' in html

    def test_default_compact_when_missing(self) -> None:
        """When card_view_mode is not passed, renders compact (backward compat)."""
        # Render without card_view_mode parameter
        cards = [{"card_id": 1, "word": "Hund", "definition": "dog", "again_count": 3}]
        html = render_template(
            "story/story_generator.html",
            cards=cards,
            cards_json=safe_json_for_html(cards),
            tweaks=[],
            tweaks_json=safe_json_for_html([]),
            tts_configured="false",
            fsrs_enabled=False,
            selected_strategy="most_fails",
            selected_days_back=0,
            selected_suspended="exclude",
            clickable_words="true",
            # card_view_mode intentionally omitted
        )
        assert 'class="word-tag"' in html
        assert '<table class="card-table"' not in html

    def test_js_card_view_mode_variable_detailed(self) -> None:
        """JS gets window.cardViewMode = 'detailed' when in detailed mode."""
        html = _render_with_view_mode("detailed")
        assert "window.cardViewMode = 'detailed'" in html

    def test_js_card_view_mode_variable_compact(self) -> None:
        """JS gets window.cardViewMode = 'compact' when in compact mode."""
        html = _render_with_view_mode("compact")
        assert "window.cardViewMode = 'compact'" in html

    def test_swap_view_mode_function_exists_compact(self) -> None:
        """Compact mode includes the _swapViewMode JS function."""
        html = _render_with_view_mode("compact")
        assert "window._swapViewMode" in html

    def test_swap_view_mode_function_exists_detailed(self) -> None:
        """Detailed mode includes the _swapViewMode JS function."""
        html = _render_with_view_mode("detailed")
        assert "window._swapViewMode" in html
