"""Settings dialog — pure QDialog + AnkiWebView shell.

Phase 0 of the Svelte migration. All tab content is rendered by the
settings_ui Svelte bundle. Python is a pure backend: it builds the
initial state JSON, handles bridge commands, and writes config on save.

Old Qt tab widgets (ai_tab, fields_tab, etc.) remain as dead code until
their respective migration phases.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from aqt import mw
from aqt.qt import QDialog, QVBoxLayout
from aqt.webview import AnkiWebView

from .commands import handle_settings_command
from .initial_state import build_initial_state

logger = logging.getLogger(__name__)

_BUNDLE_DIR = Path(__file__).parent.parent / "templates" / "settings"
_BUNDLE_JS = _BUNDLE_DIR / "settings_bundle.js"
_BUNDLE_CSS = _BUNDLE_DIR / "settings_bundle.css"


class SettingsDialog(QDialog):
    """Settings dialog backed by a single AnkiWebView running the Svelte UI."""

    def __init__(self, parent: object) -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self.setWindowTitle("Anki Short Story — Settings")
        self.setMinimumWidth(900)
        self.setMinimumHeight(650)

        config = mw.addonManager.getConfig(__name__) or {}

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self._webview = AnkiWebView(parent=self)
        # Allow bridge commands even when no collection is open (settings can
        # be opened from the profile screen where mw.col may be None).
        self._webview.requiresCol = False

        def _eval_fn(js: str) -> None:
            logger.debug("settings eval → %s", js[:120])
            self._webview.eval(js)

        def _on_bridge_cmd(cmd: str) -> bool:
            logger.debug("settings bridge cmd → %s", cmd[:80])
            return handle_settings_command(cmd, _eval_fn, self)

        self._webview.set_bridge_command(_on_bridge_cmd, self)

        html = _render_settings_html(config)
        logger.info("settings HTML rendered (%d chars)", len(html))
        self._webview.setHtml(html)

        main_layout.addWidget(self._webview)

    def run_js(self, script: str, callback=None) -> None:
        """Evaluate JavaScript in the settings webview."""
        if callback is None:
            self._webview.eval(script)
            return
        self._webview.page().runJavaScript(script, callback)


# ---------------------------------------------------------------------------
# HTML rendering
# ---------------------------------------------------------------------------

def _render_settings_html(config: dict) -> str:
    """Render the settings HTML page with the Svelte bundle embedded.

    Args:
        config: Current add-on config dict.

    Returns:
        Complete HTML string ready for AnkiWebView.setHtml().
    """
    try:
        initial_state_json = build_initial_state(config)
    except Exception:
        logger.exception("build_initial_state failed, using fallback")
        initial_state_json = json.dumps({"config": config, "note_types": [],
                                         "providers": [], "tts_providers": [],
                                         "addon_dir": "", "log_file_path": "",
                                         "version": ""})

    # Escape </script> sequences inside JSON to avoid breaking the HTML
    initial_state_json = initial_state_json.replace("</script>", "<\\/script>")

    if _BUNDLE_JS.exists():
        bundle_js = _BUNDLE_JS.read_text(encoding="utf-8")
        logger.info("settings bundle JS loaded (%d chars)", len(bundle_js))
    else:
        bundle_js = ""
        logger.error("settings bundle JS NOT FOUND at %s", _BUNDLE_JS)

    if _BUNDLE_CSS.exists():
        bundle_css = _BUNDLE_CSS.read_text(encoding="utf-8")
    else:
        bundle_css = ""

    js_error_reporter = r"""
window.addEventListener('error', function(e) {
    var msg = 'frontend_log:' + JSON.stringify({
        level: 'error',
        message: (e.message || 'unknown') + ' @ ' + (e.filename || '?') + ':' + (e.lineno || '?')
    });
    if (typeof pycmd === 'function') { pycmd(msg); }
    else { console.error('[settings] JS error (pycmd not ready):', e.message); }
});
window.addEventListener('unhandledrejection', function(e) {
    var msg = 'frontend_log:' + JSON.stringify({
        level: 'error',
        message: 'Unhandled rejection: ' + String(e.reason || 'unknown')
    });
    if (typeof pycmd === 'function') { pycmd(msg); }
    else { console.error('[settings] Unhandled rejection (pycmd not ready):', e.reason); }
});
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
