"""
anki-short-story — Anki add-on.

See DEBUGGING.md at the project root for how to connect this to Anki
and how to attach a debugger.
"""

import logging
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Logging setup — INFO by default, DEBUG toggled via config (see _apply_log_level)
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(name)s: %(levelname)s: %(message)s"
)
logger = logging.getLogger("anki_short_story")
logger.setLevel(logging.INFO)

# ---------------------------------------------------------------------------
# Vendor path setup — must come before any imports that need vendored packages
# ---------------------------------------------------------------------------
_VENDOR = Path(__file__).parent / "vendor"
if str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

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
from aqt import gui_hooks, mw  # noqa: E402
from aqt.qt import qconnect  # noqa: E402

# ---------------------------------------------------------------------------
# Problematic-cards summary — fires once when the review session ends
# ---------------------------------------------------------------------------
from .congrats_page import on_overview_did_refresh  # noqa: E402
from .reviewer_menu import setup_reviewer_menu  # noqa: E402

gui_hooks.overview_did_refresh.append(on_overview_did_refresh)
setup_reviewer_menu()

# ---------------------------------------------------------------------------
# Settings — "Config" button in the add-on manager opens our custom dialog
# ---------------------------------------------------------------------------


def _apply_log_level():
    """Read debug_logging from config and set log level accordingly."""
    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}
    if config.get("debug_logging", False):
        logger.setLevel(logging.DEBUG)
        logger.debug("debug logging enabled via config")


def _open_settings():
    from .settings import SettingsDialog  # lazy: settings.py imports Qt widgets

    dlg = SettingsDialog(mw)
    dlg.exec()
    return False  # suppress Anki's default JSON config editor


def _setup_menu():
    """Add submenu to Tools menu when the main window initializes"""
    submenu = mw.form.menuTools.addMenu("Anki Short Story")
    action = submenu.addAction("Short Story Settings")
    qconnect(action.triggered, _open_settings)


def _cleanup_tts_temp():
    """Clean up leftover TTS temp files from previous sessions."""
    from .tts import cleanup_tts_files

    temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
    cleanup_tts_files(temp_dir)


# Register startup callbacks
gui_hooks.main_window_did_init.append(_apply_log_level)
gui_hooks.main_window_did_init.append(_setup_menu)
gui_hooks.main_window_did_init.append(_cleanup_tts_temp)

# Keep config action for backwards compatibility (Tools → Add-ons → Config)
mw.addonManager.setConfigAction(__name__, _open_settings)

logger.info("add-on loaded")
