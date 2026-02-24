"""Prompt builder settings tab.

Provides a Svelte-based UI for editing the LLM prompt template and
user-defined variables. Each variable holds a list of possible values;
on every story generation one value per variable is chosen randomly.

Architecture: SETTINGS_TAB layer — may import aqt/Qt and PURE modules
(prompt_validator, story_service). Must NOT import CORE_LOGIC (llm, prompt)
or UI modules directly.
"""

from __future__ import annotations

import copy
import json
import logging
from collections.abc import Callable
from pathlib import Path

logger = logging.getLogger(__name__)

# Module-level state dict — stores the last state synced from the Svelte UI.
# Populated by handle_prompt_bridge_command("prompt_save_state:...")
# Read by save_prompt_config() when the settings dialog is accepted.
_current_state: dict = {}

_BUNDLE_DIR = Path(__file__).parent.parent / "templates" / "settings"
_BUNDLE_JS = _BUNDLE_DIR / "prompt_tab_bundle.js"
_BUNDLE_CSS = _BUNDLE_DIR / "prompt_tab_bundle.css"


# ---------------------------------------------------------------------------
# Public API — called by settings/__init__.py
# ---------------------------------------------------------------------------

def create_prompt_tab(config: dict):
    """Create the Prompt tab widget with an embedded Svelte webview.

    Args:
        config: Current add-on config dict.

    Returns:
        QWidget containing the AnkiWebView.
    """
    from aqt.qt import QVBoxLayout, QWidget
    from aqt.webview import AnkiWebView

    logger.info("create_prompt_tab: creating QWidget + AnkiWebView")

    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(0, 0, 0, 0)

    webview = AnkiWebView(parent=tab)
    # Allow bridge commands even when no collection is open (settings dialog
    # can be opened from the profile screen where mw.col may be None).
    webview.requiresCol = False
    logger.info("create_prompt_tab: AnkiWebView created, requiresCol=False")

    def _eval_fn(js: str) -> None:
        logger.debug("create_prompt_tab: eval → %s", js[:120])
        webview.eval(js)

    def _on_bridge_cmd(cmd: str) -> bool:
        logger.debug("create_prompt_tab: bridge cmd received → %s", cmd[:80])
        if cmd.startswith("prompt_"):
            handle_prompt_bridge_command(cmd, _eval_fn, _get_default_config())
            return True
        return False

    webview.set_bridge_command(_on_bridge_cmd, tab)
    logger.info("create_prompt_tab: bridge command handler registered")

    html = _render_prompt_tab_html(config)
    logger.info("create_prompt_tab: HTML generated (%d chars), calling setHtml", len(html))
    webview.setHtml(html)

    layout.addWidget(webview)
    logger.info("create_prompt_tab: webview added to layout, tab ready")
    return tab


def handle_prompt_bridge_command(
    cmd: str,
    eval_fn: Callable[[str], None],
    default_config: dict,
) -> None:
    """Handle a prompt_* bridge command from the Svelte UI.

    Args:
        cmd: The raw bridge command string.
        eval_fn: Callable that evaluates a JS string in the webview.
        default_config: The shipped defaults config (for prompt_reset_defaults).
    """
    if cmd.startswith("prompt_save_state:"):
        _handle_save_state(cmd[len("prompt_save_state:"):], eval_fn)
    elif cmd.startswith("prompt_validate:"):
        _handle_validate(cmd[len("prompt_validate:"):], eval_fn)
    elif cmd.startswith("prompt_preview:"):
        _handle_preview(cmd[len("prompt_preview:"):], eval_fn)
    elif cmd == "prompt_reset_defaults":
        _handle_reset_defaults(eval_fn, default_config)
    elif cmd.startswith("prompt_js_error:"):
        logger.error("prompt_tab JS error: %s", cmd[len("prompt_js_error:"):])
    else:
        logger.debug("handle_prompt_bridge_command: unknown command: %s", cmd[:50])


def save_prompt_config() -> dict:
    """Return a copy of the last state synced from the Svelte UI.

    Called by SettingsDialog.accept() to persist the prompt configuration.

    Returns:
        Dict with keys ``template`` (str) and ``variables`` (list of dicts).
    """
    return copy.deepcopy(_current_state)


# ---------------------------------------------------------------------------
# Bridge command handlers — private
# ---------------------------------------------------------------------------

def _handle_save_state(payload_str: str, eval_fn: Callable[[str], None]) -> None:
    """Fire-and-forget: store state synced from the Svelte UI."""
    global _current_state
    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        logger.debug("prompt_save_state: JSON decode error")
        return

    variables: list[dict] = payload.get("variables", [])

    # Guard: reject reserved variable names
    for var in variables:
        name = var.get("name", "")
        if name.lower() == "card":
            error_payload = {"error": 'Variable name "card" is reserved.'}
            eval_fn(f"window.onSaveError({json.dumps(error_payload)})")
            return

    _current_state = {
        "template": payload.get("template", ""),
        "variables": variables,
    }
    logger.debug("prompt_save_state: stored state (variables=%d)", len(variables))


def _handle_validate(payload_str: str, eval_fn: Callable[[str], None]) -> None:
    """Validate the template and return result to JS via onValidationResult."""
    from ..prompt_validator import validate_template

    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        eval_fn(f"window.onValidationResult({json.dumps({'valid': False, 'message': 'Invalid JSON payload'})})")
        return

    template_str: str = payload.get("template", "")
    variables: list[dict] = payload.get("variables", [])
    variable_names = frozenset(v.get("name", "") for v in variables if v.get("name"))

    validation = validate_template(template_str, prompt_variable_names=variable_names)
    result: dict = {
        "valid": validation.valid,
        "message": validation.error_message,
        "warnings": validation.warnings,
    }
    eval_fn(f"window.onValidationResult({json.dumps(result)})")


def _handle_preview(payload_str: str, eval_fn: Callable[[str], None]) -> None:
    """Render a preview of the prompt and return via onPreviewResult."""
    from ..story_service import render_prompt_preview

    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        result: dict = {"error": "Invalid JSON payload", "prompt_text": None}
        eval_fn(f"window.onPreviewResult({json.dumps(result)})")
        return

    template_str: str = payload.get("template", "")
    variables: list[dict] = payload.get("variables", [])

    rendered = render_prompt_preview(template_str, variables)
    if rendered is None:
        result = {"error": "Invalid template — could not render.", "prompt_text": None}
    else:
        # Build variable_choices for display (same as what render_prompt_preview chose)
        from ..story_service import _build_variable_context
        choices = _build_variable_context({"prompt_variables": variables})
        result = {
            "prompt_text": rendered,
            "variable_choices": choices,
        }
    eval_fn(f"window.onPreviewResult({json.dumps(result)})")


def _handle_reset_defaults(eval_fn: Callable[[str], None], default_config: dict) -> None:
    """Return default template and variables to JS via onDefaultsLoaded."""
    template = default_config.get("llm", {}).get("prompt_template", "")
    variables = default_config.get("prompt_variables", [])
    payload = {"template": template, "variables": variables}
    eval_fn(f"window.onDefaultsLoaded({json.dumps(payload)})")


# ---------------------------------------------------------------------------
# HTML rendering — private
# ---------------------------------------------------------------------------

def _render_prompt_tab_html(config: dict) -> str:
    """Render the prompt tab HTML wrapper with the Svelte bundle + initial state.

    Args:
        config: Current add-on config dict (provides initial state for the UI).

    Returns:
        Complete HTML string ready for webview.setHtml().
    """
    initial_state = {
        "template": config.get("llm", {}).get("prompt_template", ""),
        "variables": config.get("prompt_variables", []),
    }

    if _BUNDLE_JS.exists():
        bundle_js = _BUNDLE_JS.read_text(encoding="utf-8")
        logger.info("_render_prompt_tab_html: bundle JS loaded (%d chars) from %s", len(bundle_js), _BUNDLE_JS)
    else:
        bundle_js = ""
        logger.error("_render_prompt_tab_html: bundle JS NOT FOUND at %s", _BUNDLE_JS)

    if _BUNDLE_CSS.exists():
        bundle_css = _BUNDLE_CSS.read_text(encoding="utf-8")
        logger.info("_render_prompt_tab_html: bundle CSS loaded (%d chars) from %s", len(bundle_css), _BUNDLE_CSS)
    else:
        bundle_css = ""
        logger.warning("_render_prompt_tab_html: bundle CSS not found at %s", _BUNDLE_CSS)

    logger.info(
        "_render_prompt_tab_html: initial_state has template (%d chars), %d variables",
        len(initial_state["template"]),
        len(initial_state["variables"]),
    )

    initial_state_json = json.dumps(initial_state).replace("</script>", "<\\/script>")

    # JS error reporter: forwards uncaught errors to Python via pycmd so they
    # appear in the add-on log even before the Svelte app has mounted.
    js_error_reporter = r"""
window.addEventListener('error', function(e) {
    var msg = 'prompt_js_error:' + (e.message || 'unknown') + ' @ ' + (e.filename || '?') + ':' + (e.lineno || '?');
    if (typeof pycmd === 'function') { pycmd(msg); }
    else { console.error('[prompt_tab] JS error (pycmd not yet ready):', e.message); }
});
window.addEventListener('unhandledrejection', function(e) {
    var msg = 'prompt_js_error:unhandled promise rejection: ' + (e.reason || 'unknown');
    if (typeof pycmd === 'function') { pycmd(msg); }
    else { console.error('[prompt_tab] Unhandled rejection (pycmd not yet ready):', e.reason); }
});
console.log('[prompt_tab] HTML loaded, __INITIAL_STATE__ keys:', Object.keys(window.__INITIAL_STATE__ || {}));
"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <style>{bundle_css}</style>
</head>
<body>
  <div id="app"></div>
  <script>window.__INITIAL_STATE__ = {initial_state_json};</script>
  <script>{js_error_reporter}</script>
  <script>{bundle_js}</script>
</body>
</html>"""


def _get_default_config() -> dict:
    """Load the shipped default config (config.json)."""
    try:
        from aqt import mw
        addon = mw.addonManager.addonFromModule(__name__)
        defaults = mw.addonManager.addonConfigDefaults(addon)
        return defaults or {}
    except Exception:
        return {}
