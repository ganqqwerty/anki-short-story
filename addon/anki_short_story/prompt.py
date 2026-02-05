"""Prompt template rendering using Jinja2.

Renders the LLM prompt from a Jinja2 template and card data. This module is
pure-function and fully testable outside Anki.
"""

from __future__ import annotations

from jinja2 import Template, TemplateError


def render_prompt(card_data: list[dict[str, str]], template_str: str) -> str | None:
    """Render the Jinja2 prompt template with card data.

    Args:
        card_data: List of dicts with keys: word, definition, sentence, again_count
        template_str: Jinja2 template string

    Returns:
        Rendered prompt string, or None if template is invalid or rendering fails.

    The card_data is passed to the template as the `cards` variable, so in Jinja2
    you can write: `{% for card in cards %}{{ card.word }}{% endfor %}`
    """
    try:
        template = Template(template_str)
        return template.render(cards=card_data)
    except TemplateError:
        return None
