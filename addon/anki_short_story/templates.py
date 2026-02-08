"""Template rendering utilities using Jinja2.

Renders HTML templates for the congrats page and story dialogs. Templates are
stored in the templates/ directory and are rendered with structured data.
"""

import json
import logging
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, TemplateError, select_autoescape

logger = logging.getLogger(__name__)


def safe_json_for_html(data: Any) -> str:
    """JSON encode data, safe for embedding in HTML script tags.

    Escapes </script> to prevent breaking out of script blocks.
    This prevents XSS when JSON data contains user-controlled content
    like "</script><img onerror=alert(1)>".

    Args:
        data: Any JSON-serializable data

    Returns:
        JSON string safe for use in HTML <script> tags
    """
    return json.dumps(data).replace('</script>', '<\\/script>')

# Template directory relative to this file
TEMPLATE_DIR = Path(__file__).parent / "templates"

# Initialize Jinja2 environment once
_env = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    autoescape=select_autoescape(["html", "xml"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


def render_template(template_name: str, **context: Any) -> str:
    """Render a template with the given context.

    Args:
        template_name: Path to template relative to templates/ directory
                      (e.g., 'congrats/problematic_cards.html')
        **context: Variables to pass to the template

    Returns:
        Rendered HTML string, or error message if template fails
    """
    logger.debug("render_template: %s", template_name)
    try:
        template = _env.get_template(template_name)
        result = template.render(**context)
        logger.debug("render_template: rendered length=%d", len(result))
        return result
    except TemplateError as e:
        logger.debug("render_template: error in %s: %s", template_name, e)
        return f'<div style="color:red;">Template error: {e}</div>'


