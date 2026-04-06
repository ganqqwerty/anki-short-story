"""Story dialog — Svelte-powered dialog for story generation.

Provides ``StoryWebDialog``, a non-modal ``QDialog`` with an ``AnkiWebView``
running the story_ui Svelte bundle.  Both ``congrats_page.py`` and
``reviewer_menu.py`` open this dialog via ``StoryWebDialog.open_if_cards()``.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from aqt import mw
from aqt.qt import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, qconnect
from aqt.webview import AnkiWebView

from ._version import __version__

logger = logging.getLogger(__name__)

_BUNDLE_DIR = Path(__file__).parent / "templates" / "story_svelte"
_BUNDLE_JS = _BUNDLE_DIR / "story_bundle.js"
_BUNDLE_CSS = _BUNDLE_DIR / "story_bundle.css"


def _is_dark_theme() -> bool:
    """Detect if Anki is using dark theme."""
    try:
        from aqt.theme import theme_manager
        if hasattr(theme_manager, 'night_mode'):
            return bool(theme_manager.night_mode)
    except Exception:
        pass

    try:
        palette = mw.app.palette()
        bg_color = palette.color(palette.ColorRole.Window)
        return bool(bg_color.lightness() < 128)
    except Exception:
        pass

    return False


def _render_story_html(
    cards: list[dict],
    config: dict,
    deck_id: int,
    unmapped_note_types: list[str],
) -> str:
    """Render the story HTML page with the Svelte bundle embedded."""
    from .card_strategies import is_fsrs_enabled
    from .story_initial_state import build_story_initial_state

    is_dark_mode = _is_dark_theme()
    fsrs_enabled = is_fsrs_enabled(mw.col, deck_id)

    try:
        initial_state_json = build_story_initial_state(
            cards=cards,
            config=config,
            unmapped_note_types=unmapped_note_types,
            is_dark_mode=is_dark_mode,
            fsrs_enabled=fsrs_enabled,
        )
    except Exception:
        logger.exception("build_story_initial_state failed, using fallback")
        from .story_initial_state import default_initial_state
        initial_state_json = json.dumps(
            default_initial_state(is_dark_mode, __version__),
        )

    initial_state_json = initial_state_json.replace("</script>", "<\\/script>")

    if _BUNDLE_JS.exists():
        bundle_js = _BUNDLE_JS.read_text(encoding="utf-8")
        logger.info("story bundle JS loaded (%d chars)", len(bundle_js))
    else:
        bundle_js = ""
        logger.error("story bundle JS NOT FOUND at %s", _BUNDLE_JS)

    bundle_css = _BUNDLE_CSS.read_text(encoding="utf-8") if _BUNDLE_CSS.exists() else ""

    js_error_reporter = r"""
window.addEventListener('error', function(e) {
    var msg = 'frontend_log:' + JSON.stringify({
        level: 'error',
        message: (e.message || 'unknown') + ' @ ' + (e.filename || '?') + ':' + (e.lineno || '?')
    });
    if (typeof pycmd === 'function') { pycmd(msg); }
    else { console.error('[story] JS error (pycmd not ready):', e.message); }
});
window.addEventListener('unhandledrejection', function(e) {
    var msg = 'frontend_log:' + JSON.stringify({
        level: 'error',
        message: 'Unhandled rejection: ' + String(e.reason || 'unknown')
    });
    if (typeof pycmd === 'function') { pycmd(msg); }
    else { console.error('[story] Unhandled rejection (pycmd not ready):', e.reason); }
});
"""

    return f"""<!DOCTYPE html>
<html lang="en" class="{"dark" if is_dark_mode else ""}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <style>{bundle_css}</style>
</head>
<body class="{"dark" if is_dark_mode else ""}">
  <div id="app"></div>
  <script>window.__INITIAL_STATE__ = {initial_state_json};</script>
  <script>{js_error_reporter}</script>
  <script>{bundle_js}</script>
</body>
</html>"""


class StoryWebDialog(QDialog):
    """Non-modal dialog with webview to display story generator UI.

    Singleton tracking ensures only one instance is open at a time.
    """

    _instance: "StoryWebDialog" | None = None

    def __init__(
        self,
        parent: object,
        deck_id: int,
        cards: list[dict],
        unmapped_note_types: list[str] | None = None,
    ) -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self.cards = cards
        self.deck_id = deck_id
        self.unmapped_note_types = unmapped_note_types or []

        from .db_helpers import get_deck_name
        deck_name = get_deck_name(mw.col, deck_id)
        self.setWindowTitle(f"Generating Short Story for the Deck {deck_name}")

        self.setMinimumSize(900, 700)
        self.setModal(False)

        layout = QVBoxLayout(self)

        self.webview = AnkiWebView(parent=self)
        self.webview.set_bridge_command(self._on_bridge_cmd, self)
        layout.addWidget(self.webview)

        btn_layout = QHBoxLayout()
        version_label = QLabel(f"v{__version__}")
        version_label.setStyleSheet("color: gray; font-size: 11px;")
        btn_layout.addWidget(version_label)
        btn_layout.addStretch()
        close_btn = QPushButton("Close")
        qconnect(close_btn.clicked, self.close)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

        self._load_ui()

    def _load_ui(self) -> None:
        """Render and load the story Svelte UI.

        Re-fetches cards and unmapped note types from the database so that
        config changes (e.g. new field mappings added in settings) are
        reflected immediately.
        """
        config = mw.addonManager.getConfig(
            mw.addonManager.addonFromModule(__name__),
        ) or {}

        from .story_service import get_cards_for_story_with_strategy

        card_sel = config.get("card_selection", {})
        self.cards, self.unmapped_note_types = get_cards_for_story_with_strategy(
            mw.col,
            config,
            strategy=card_sel.get("strategy", "most_fails"),
            days_back=card_sel.get("days_back", 0),
            suspended=card_sel.get("suspended", "exclude"),
            deck_id=self.deck_id,
        )

        html = _render_story_html(
            self.cards, config, self.deck_id, self.unmapped_note_types,
        )
        logger.info("Story HTML rendered (%d chars)", len(html))
        self.webview.setHtml(html)
        logger.debug(
            "StoryWebDialog loaded with %d cards",
            len(self.cards),
        )

    def run_js(self, script: str, callback=None) -> None:
        """Evaluate JavaScript in the webview.

        When *callback* is provided, this uses the page-level async evaluation
        hook. Otherwise it mirrors normal UI behavior via ``webview.eval``.
        """
        if callback is None:
            self.webview.eval(script)
            return
        self.webview.page().runJavaScript(script, callback)

    def dispatch_bridge_command(self, cmd: str) -> None:
        """Public wrapper for bridge command dispatch used by E2E tests."""
        self._on_bridge_cmd(cmd)

    def _on_bridge_cmd(self, cmd: str) -> None:
        """Handle pycmd() calls from the Svelte UI."""
        from .story_dialog_commands import handle_story_command

        logger.debug("StoryWebDialog bridge received: %s", cmd[:80])
        handle_story_command(
            cmd, self.webview.eval, deck_id=self.deck_id,
            on_settings_closed=self._load_ui,
        )

    def closeEvent(self, event: object) -> None:
        """Clean up TTS temp files and clear singleton instance."""
        import os

        from .tts import cleanup_tts_files

        temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
        cleanup_tts_files(temp_dir)

        if StoryWebDialog._instance is self:
            StoryWebDialog._instance = None

        super().closeEvent(event)  # type: ignore[arg-type]

    @classmethod
    def current(cls) -> "StoryWebDialog" | None:
        """Return the currently open story dialog, if any."""
        return cls._instance

    @classmethod
    def open_if_cards(cls, parent: object, deck_id: int) -> bool:
        """Open the dialog for *deck_id* using the current card-selection filters.

        The dialog is shown even when the current filters match no cards so the
        user can adjust the controls in-window (for example, increasing
        ``days_back``).
        """
        config = mw.addonManager.getConfig(
            mw.addonManager.addonFromModule(__name__),
        ) or {}

        from .story_service import get_cards_for_story_with_strategy

        card_sel = config.get("card_selection", {})
        cards, unmapped_note_types = get_cards_for_story_with_strategy(
            mw.col,
            config,
            strategy=card_sel.get("strategy", "most_fails"),
            days_back=card_sel.get("days_back", 0),
            suspended=card_sel.get("suspended", "exclude"),
            deck_id=deck_id,
        )

        if cls._instance is not None:
            cls._instance.close()
            cls._instance = None

        dialog = cls(parent, deck_id, cards, unmapped_note_types)
        cls._instance = dialog

        dialog.showMaximized()
        dialog.raise_()
        dialog.activateWindow()
        return True
