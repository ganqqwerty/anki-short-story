"""Template rendering utilities using Jinja2.

Renders HTML templates for the congrats page. Templates are stored in the
templates/ directory and are rendered with structured data.
"""

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, TemplateError, select_autoescape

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
    try:
        template = _env.get_template(template_name)
        return template.render(**context)
    except TemplateError as e:
        # Fallback to error message if template fails
        return f'<div style="color:red;">Template error: {e}</div>'
