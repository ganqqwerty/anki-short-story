"""Tests for templates.py - HTML template rendering."""

from unittest.mock import MagicMock, patch

import pytest


class TestRenderTemplate:
    """Test HTML template rendering with Jinja2."""

    def test_renders_simple_template(self):
        from anki_short_story.templates import render_template

        result = render_template("story/story_generator.html", cards=[])

        assert result is not None
        assert "story" in result.lower() or "generate" in result.lower()

    def test_renders_with_context_variables(self):
        from anki_short_story.templates import render_template

        cards = [
            {"word": "test", "definition": "a trial", "sentence": "This is a test."}
        ]

        result = render_template("story/story_generator.html", cards=cards)

        assert result is not None
        assert "test" in result

    def test_handles_template_error_gracefully(self):
        """Test that TemplateError is caught and returns error message."""
        from anki_short_story.templates import render_template
        from jinja2 import TemplateError

        # Patch the module-level _env to raise a TemplateError
        with patch("anki_short_story.templates._env") as mock_env:
            mock_template = MagicMock()
            mock_template.render.side_effect = TemplateError("Undefined variable: foo")
            mock_env.get_template.return_value = mock_template

            result = render_template("test.html", foo="bar")

            assert "Template error" in result
            assert "color:red" in result

    def test_autoescape_enabled(self):
        """Test that autoescape is enabled (prevents XSS)."""
        from anki_short_story.templates import _env

        # autoescape is a function in Jinja2, not a boolean
        assert callable(_env.autoescape)
