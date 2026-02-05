"""
Hello World — minimal Anki add-on.
Adds a "Hello World" entry to the Tools menu.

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
    print("hello_world: debugpy listening on port 5678 — waiting for VS Code to attach...")
    debugpy.wait_for_client()
    print("hello_world: debugger attached")

# ---------------------------------------------------------------------------
# Add-on logic
# ---------------------------------------------------------------------------
from aqt import mw, gui_hooks  # noqa: E402
from aqt.qt import *  # noqa: E402, F403
from aqt.utils import showInfo  # noqa: E402


def hello_world():
    showInfo("Hello World from Anki!")


def _add_menu():
    action = QAction("Hello World", mw)
    action.triggered.connect(hello_world)
    mw.form.menuTools.addAction(action)


gui_hooks.profile_did_open.append(_add_menu)

# ---------------------------------------------------------------------------
# Problematic-cards summary — fires once when the review session ends
# ---------------------------------------------------------------------------
from .problematic_cards import show_problematic_cards  # noqa: E402

_shown_this_session = False


def _on_overview_did_refresh(overview) -> None:
    global _shown_this_session
    if overview.mw.col.sched._is_finished():
        if not _shown_this_session:
            _shown_this_session = True
            show_problematic_cards(overview.mw.col)
    else:
        _shown_this_session = False


gui_hooks.overview_did_refresh.append(_on_overview_did_refresh)

print("hello_world: add-on loaded")
