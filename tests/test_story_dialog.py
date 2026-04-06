"""Focused unit tests for story_dialog.py behavior contracts."""

from __future__ import annotations

from unittest.mock import MagicMock, patch


class TestRenderStoryHtml:
    """Test HTML rendering behavior that is hard to see from pure service tests."""

    def test_falls_back_to_default_initial_state_and_escapes_script_tags(self):
        from anki_short_story.story_dialog import _render_story_html

        bundle_js = MagicMock()
        bundle_js.exists.return_value = True
        bundle_js.read_text.return_value = "console.log('bundle');"

        bundle_css = MagicMock()
        bundle_css.exists.return_value = True
        bundle_css.read_text.return_value = "body{color:black;}"

        fallback_state = {
            "cards": [{"word": "</script>"}],
            "tweaks": [],
            "config": {"annotated_mode": False},
            "hobo_mode": {"active": False},
            "fsrs_enabled": False,
            "unmapped_note_types": [],
            "is_dark_mode": True,
            "version": "test-version",
        }

        with (
            patch("anki_short_story.story_dialog._is_dark_theme", return_value=True),
            patch("anki_short_story.story_dialog._BUNDLE_JS", bundle_js),
            patch("anki_short_story.story_dialog._BUNDLE_CSS", bundle_css),
            patch("anki_short_story.card_strategies.is_fsrs_enabled", return_value=False),
            patch(
                "anki_short_story.story_initial_state.build_story_initial_state",
                side_effect=RuntimeError("boom"),
            ),
            patch(
                "anki_short_story.story_initial_state.default_initial_state",
                return_value=fallback_state,
            ),
        ):
            html = _render_story_html([], {}, 3, [])

        assert 'window.__INITIAL_STATE__ = {"cards": [{"word": "<\\/script>"}]' in html
        assert "<html lang=\"en\" class=\"dark\">" in html
        assert "console.log('bundle');" in html
        assert "body{color:black;}" in html
