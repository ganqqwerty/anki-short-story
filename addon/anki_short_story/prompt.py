"""Prompt template rendering using Jinja2.

Renders the LLM prompt from a Jinja2 template and card data. This module is
pure-function and fully testable outside Anki.

Uses SandboxedEnvironment to prevent malicious templates from accessing
Python internals (e.g., __class__, __mro__, __subclasses__).
"""

from __future__ import annotations

import logging
from typing import Union

from jinja2 import TemplateError
from jinja2.sandbox import SandboxedEnvironment

logger = logging.getLogger(__name__)

# Sandboxed environment blocks access to dangerous attributes
_sandbox = SandboxedEnvironment()


def render_prompt(
    card_data: list[dict[str, str]],
    template_str: str,
    extra_context: Union[dict[str, str], None] = None,
) -> Union[str, None]:
    """Render the Jinja2 prompt template with card data.

    Args:
        card_data: List of dicts with keys: word, definition, sentence, again_count
        template_str: Jinja2 template string (from user config)
        extra_context: Optional dict of additional variables to inject into the template context.
            These are accessible as top-level variables (e.g. ``{{ Genre }}``).

    Returns:
        Rendered prompt string, or None if template is invalid or rendering fails.

    The card_data is passed to the template as the `cards` variable, so in Jinja2
    you can write: `{% for card in cards %}{{ card.word }}{% endfor %}`

    Security: Uses SandboxedEnvironment to prevent template injection attacks.
    User-provided templates cannot access Python object internals.
    """
    logger.debug("render_prompt: card_count=%d, template_length=%d", len(card_data), len(template_str))
    try:
        template = _sandbox.from_string(template_str)
        context: dict = {"cards": card_data}
        if extra_context:
            context.update(extra_context)
        result = template.render(**context)
        logger.debug("render_prompt: rendered length=%d", len(result))
        return result
    except TemplateError:
        logger.debug("render_prompt: template error")
        return None
