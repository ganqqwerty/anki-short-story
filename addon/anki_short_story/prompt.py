"""Prompt template rendering using Jinja2.

Renders the LLM prompt from a Jinja2 template and card data. This module is
pure-function and fully testable outside Anki.

Uses SandboxedEnvironment to prevent malicious templates from accessing
Python internals (e.g., __class__, __mro__, __subclasses__).
"""

from __future__ import annotations

from jinja2 import TemplateError
from jinja2.sandbox import SandboxedEnvironment

# Sandboxed environment blocks access to dangerous attributes
_sandbox = SandboxedEnvironment()


def render_prompt(card_data: list[dict[str, str]], template_str: str) -> str | None:
    """Render the Jinja2 prompt template with card data.

    Args:
        card_data: List of dicts with keys: word, definition, sentence, again_count
        template_str: Jinja2 template string (from user config)

    Returns:
        Rendered prompt string, or None if template is invalid or rendering fails.

    The card_data is passed to the template as the `cards` variable, so in Jinja2
    you can write: `{% for card in cards %}{{ card.word }}{% endfor %}`

    Security: Uses SandboxedEnvironment to prevent template injection attacks.
    User-provided templates cannot access Python object internals.
    """
    try:
        template = _sandbox.from_string(template_str)
        return template.render(cards=card_data)
    except TemplateError:
        return None
