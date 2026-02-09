"""Tests for story generator template rendering — clickable words flag."""

from anki_short_story.templates import render_template, safe_json_for_html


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
        selected_period="today",
        selected_suspended="exclude",
        clickable_words=clickable_words,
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
