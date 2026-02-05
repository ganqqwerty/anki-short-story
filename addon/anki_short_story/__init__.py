"""
anki-short-story — Anki add-on.

See DEBUGGING.md at the project root for how to connect this to Anki
and how to attach a debugger.
"""

import os
import sys

# ---------------------------------------------------------------------------
# Optional debugger hook — see DEBUGGING.md for the full workflow.
# Activate by launching Anki with:   DEBUG_ANKI=1 /Applications/Anki.app/Contents/MacOS/launcher
# Then attach in VS Code using the "Attach to Anki" configuration.
# ---------------------------------------------------------------------------
if os.environ.get("DEBUG_ANKI"):
    DEBUGPY_LIB = os.path.expanduser(
        "~/.vscode/extensions/ms-python.debugpy-2025.18.0-darwin-arm64/bundled/libs"
    )
    if DEBUGPY_LIB not in sys.path:
        sys.path.insert(0, DEBUGPY_LIB)
    import debugpy  # noqa: E402

    debugpy.listen(5678)
    print("anki_short_story: debugpy listening on port 5678 — waiting for VS Code to attach...")
    debugpy.wait_for_client()
    print("anki_short_story: debugger attached")

# ---------------------------------------------------------------------------
# Add-on logic
# ---------------------------------------------------------------------------
from aqt import mw, gui_hooks  # noqa: E402

# ---------------------------------------------------------------------------
# Problematic-cards summary — fires once when the review session ends
# ---------------------------------------------------------------------------
import json  # noqa: E402

from .problematic_cards import build_html  # noqa: E402

_shown_this_session = False


def _inject_into_congrats(overview, html: str) -> None:
    """Append HTML into the congrats page.

    The congrats page is a SvelteKit app that renders asynchronously after
    the URL loads.  The JS below polls for the .congrats container and
    appends our content once it appears.  json.dumps handles all escaping
    so the HTML is safe to embed in the JS string literal.
    """
    overview.mw.web.eval(
        f"""
        (function() {{
            if (document.getElementById('problematic-cards')) return;
            var attempts = 0;
            function tryInject() {{
                var container = document.querySelector('.congrats');
                if (container) {{
                    var div = document.createElement('div');
                    div.id = 'problematic-cards';
                    div.innerHTML = {json.dumps(html)};
                    container.appendChild(div);
                }} else if (attempts < 100) {{
                    attempts++;
                    setTimeout(tryInject, 50);
                }}
            }}
            tryInject();
        }})();
        """
    )


def _on_overview_did_refresh(overview) -> None:
    global _shown_this_session
    if overview.mw.col.sched._is_finished():
        if not _shown_this_session:
            _shown_this_session = True
            config = mw.addonManager.getConfig(__name__)
            html = build_html(overview.mw.col, config)
            if html:
                _inject_into_congrats(overview, html)
    else:
        _shown_this_session = False


gui_hooks.overview_did_refresh.append(_on_overview_did_refresh)

# ---------------------------------------------------------------------------
# Settings — "Config" button in the add-on manager opens our custom dialog
# ---------------------------------------------------------------------------


def _open_settings():
    from .settings import SettingsDialog  # lazy: settings.py imports Qt widgets

    dlg = SettingsDialog(mw)
    dlg.exec()
    return False  # suppress Anki's default JSON config editor


mw.addonManager.setConfigAction(__name__, _open_settings)

print("anki_short_story: add-on loaded")
