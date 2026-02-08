"""Template rendering utilities using Jinja2.

Renders HTML templates for the congrats page and story dialogs. Templates are
stored in the templates/ directory and are rendered with structured data.
"""

import json
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, TemplateError, select_autoescape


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
    try:
        template = _env.get_template(template_name)
        return template.render(**context)
    except TemplateError as e:
        # Fallback to error message if template fails
        return f'<div style="color:red;">Template error: {e}</div>'


def render_story_generator(
    cards: list[dict],
    tweaks: list[dict[str, str]] | None = None,
) -> str:
    """Render the complete story generator UI for use in a standalone webview.

    This wraps the story_generator template in a full HTML document suitable
    for loading directly into an AnkiWebView.

    Args:
        cards: List of card data dicts with word, definition, sentence,
               again_count, and card_id fields.
        tweaks: List of tweak dicts with label and prompt keys.

    Returns:
        Complete HTML document string.
    """
    if tweaks is None:
        tweaks = []

    # Prepare JSON data for JavaScript (safe for HTML embedding)
    cards_json = safe_json_for_html([{
        "card_id": c["card_id"],
        "word": c["word"],
        "definition": c["definition"],
        "again_count": c["again_count"]
    } for c in cards])

    tweaks_json = safe_json_for_html(tweaks)

    # Render the story generator template
    content = render_template(
        "story/story_generator.html",
        cards=cards,
        cards_json=cards_json,
        tweaks=tweaks,
        tweaks_json=tweaks_json,
    )

    # Wrap in full HTML document for standalone webview
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            padding: 16px;
            margin: 0;
            line-height: 1.5;
        }}
    </style>
</head>
<body>
{content}
</body>
</html>"""
