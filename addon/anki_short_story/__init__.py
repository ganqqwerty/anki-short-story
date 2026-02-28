"""
anki-short-story — Anki add-on.

See DEBUGGING.md at the project root for how to connect this to Anki
and how to attach a debugger.
"""

import logging
import logging.handlers
import os
import sys
from pathlib import Path

from ._version import __version__  # noqa: F401  # re-exported for external callers

# ---------------------------------------------------------------------------
# Logging setup — INFO by default, DEBUG toggled via config (see _apply_log_level)
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(name)s: %(levelname)s: %(message)s"
)
logger = logging.getLogger("anki_short_story")
logger.setLevel(logging.INFO)

# File handler will be added in _setup_file_logging() after profile loads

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

from .congrats_page import (  # noqa: E402
    on_overview_did_refresh,
    on_overview_will_render_bottom,
)
from .deck_browser_menu import setup_deck_browser_menu  # noqa: E402
from .reviewer_menu import setup_reviewer_menu  # noqa: E402

gui_hooks.overview_did_refresh.append(on_overview_did_refresh)
gui_hooks.overview_will_render_bottom.append(on_overview_will_render_bottom)
setup_reviewer_menu()
setup_deck_browser_menu()

# ---------------------------------------------------------------------------
# Settings — "Config" button in the add-on manager opens our custom dialog
# ---------------------------------------------------------------------------


def _migrate_config():
    """Deep-merge defaults into user config and run versioned migrations."""
    from .config_migration import migrate_config

    addon = mw.addonManager.addonFromModule(__name__)
    user_config = mw.addonManager.getConfig(addon) or {}
    defaults = mw.addonManager.addonConfigDefaults(addon) or {}
    migrated, changed = migrate_config(user_config, defaults)
    if changed:
        mw.addonManager.writeConfig(addon, migrated)
        logger.info("config migrated to version %s", migrated.get("_config_version"))


def _setup_file_logging():
    """Add rotating file handler for persistent debug logs.

    Log file location: {profile}/addons21/{addon_id}/anki_short_story.log
    Always logs at DEBUG level to file, console respects debug_logging toggle.
    """
    try:
        addon = mw.addonManager.addonFromModule(__name__)
        addon_dir = mw.addonManager.addonsFolder(addon)
        log_file = os.path.join(addon_dir, "anki_short_story.log")

        # Create addon directory if it doesn't exist
        os.makedirs(addon_dir, exist_ok=True)

        # Add rotating file handler (max 1MB, keep 3 backups)
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=1024 * 1024,  # 1MB
            backupCount=3,
            encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)  # Always DEBUG for file
        file_formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        file_handler.setFormatter(file_formatter)

        # Add to root logger (catches all addon modules)
        root_logger = logging.getLogger("anki_short_story")
        root_logger.addHandler(file_handler)

        # Verify logging works
        logger.debug(f"File logging initialized: {log_file}")
        logger.info("Anki Short Story add-on loaded")
    except Exception as e:
        # Fallback to console if file logging fails
        print(f"Failed to set up file logging: {e}")
        logger.warning(f"File logging unavailable: {e}")


def _apply_log_level():
    """Read debug_logging from config and set console log level accordingly.

    File logging always uses DEBUG level (set in _setup_file_logging).
    This only affects console output.
    """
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
    assert submenu is not None
    action = submenu.addAction("Short Story Settings")
    assert action is not None
    qconnect(action.triggered, _open_settings)

    generate_menu = submenu.addMenu("Generate Story")
    assert generate_menu is not None
    qconnect(generate_menu.aboutToShow, lambda: _populate_deck_menu(generate_menu))


def _populate_deck_menu(menu):
    """Dynamically populate the Generate Story submenu with all decks."""
    from .db_helpers import get_all_decks

    menu.clear()
    if not mw.col:
        return
    for deck_id, deck_name in get_all_decks(mw.col):
        action = menu.addAction(deck_name)
        qconnect(action.triggered, lambda _checked=False, did=deck_id: _generate_for_deck(did))


def _generate_for_deck(deck_id: int) -> None:
    """Open story dialog for the selected deck from the Tools menu."""
    from aqt.utils import showInfo

    from .story_dialog import StoryWebDialog

    if not StoryWebDialog.open_if_cards(mw, deck_id):
        showInfo("No problematic cards found for this deck.")


def _cleanup_tts_temp():
    """Clean up leftover TTS temp files from previous sessions."""
    from .tts import cleanup_tts_files

    temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
    cleanup_tts_files(temp_dir)


# Register startup callbacks
gui_hooks.main_window_did_init.append(_migrate_config)
gui_hooks.main_window_did_init.append(_setup_file_logging)
gui_hooks.main_window_did_init.append(_apply_log_level)
gui_hooks.main_window_did_init.append(_setup_menu)
gui_hooks.main_window_did_init.append(_cleanup_tts_temp)

# Keep config action for backwards compatibility (Tools → Add-ons → Config)
mw.addonManager.setConfigAction(__name__, _open_settings)

logger.info("add-on loaded")
