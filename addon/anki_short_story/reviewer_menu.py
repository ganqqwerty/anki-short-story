"""Reviewer menu integration — adds 'Generate Short Story' to the reviewer's More menu.

This module provides the UI for generating stories during card review.
It uses the same story generator template as the congrats page for consistent UX.
The core story generation logic is in story_service.py.
Bridge command handling is in bridge_handler.py.
"""

import logging

from aqt import gui_hooks, mw
from aqt.qt import (
    QDialog,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    qconnect,
)
from aqt.utils import showInfo
from aqt.webview import AnkiWebView

from .templates import render_template, safe_json_for_html

logger = logging.getLogger(__name__)


def _render_story_generator(
    cards: list[dict],
    tweaks: list[dict[str, str]] | None = None,
    tts_configured: str = "false",
    fsrs_enabled: bool = False,
    selected_strategy: str = "most_fails",
    selected_period: str = "today",
    selected_suspended: str = "exclude",
) -> str:
    """Render the complete story generator UI for use in a standalone webview.

    Wraps the story_generator template in a full HTML document suitable
    for loading directly into an AnkiWebView.
    """
    logger.debug("_render_story_generator: card_count=%d", len(cards))
    if tweaks is None:
        tweaks = []

    cards_json = safe_json_for_html([{
        "card_id": c["card_id"],
        "word": c["word"],
        "definition": c["definition"],
        "again_count": c["again_count"]
    } for c in cards])

    tweaks_json = safe_json_for_html(tweaks)

    content = render_template(
        "story/story_generator.html",
        cards=cards,
        cards_json=cards_json,
        tweaks=tweaks,
        tweaks_json=tweaks_json,
        tts_configured=tts_configured,
        fsrs_enabled=fsrs_enabled,
        selected_strategy=selected_strategy,
        selected_period=selected_period,
        selected_suspended=selected_suspended,
    )

    logger.debug("_render_story_generator: html_length=%d", len(content))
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


class StoryWebDialog(QDialog):
    """Modal dialog with webview to display story generator UI.

    Uses the same story_generator.html template as the congrats page,
    providing identical interactive functionality (word tags, generate button, etc.).
    """

    def __init__(self, parent, cards: list[dict], deck_id: int | None = None):
        super().__init__(parent)
        self.cards = cards
        self.deck_id = deck_id
        self.setWindowTitle("Short Story")
        self.setMinimumSize(650, 550)
        self.setModal(True)

        layout = QVBoxLayout(self)

        # Web view for rich HTML content
        self.webview = AnkiWebView(parent=self)
        self.webview.set_bridge_command(self._on_bridge_cmd, self)
        layout.addWidget(self.webview)

        # Close button
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        close_btn = QPushButton("Close")
        qconnect(close_btn.clicked, self.close)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

        # Load the story generator UI
        self._load_ui()

    def _load_ui(self):
        """Render and load the story generator template."""
        from .card_strategies import is_fsrs_enabled

        config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}
        tweaks = (config or {}).get("tweaks", [])

        # Check if TTS is configured
        tts_config = config.get("tts", {})
        tts_provider = tts_config.get("provider", "")
        tts_has_key = bool(tts_config.get(tts_provider, {}).get("api_key", "")) if tts_provider else False
        tts_configured = "true" if (tts_provider and tts_has_key) else "false"

        # Card selection defaults
        fsrs_enabled = is_fsrs_enabled(mw.col, self.deck_id)
        card_sel = config.get("card_selection", {})

        html = _render_story_generator(
            self.cards,
            tweaks=tweaks,
            tts_configured=tts_configured,
            fsrs_enabled=fsrs_enabled,
            selected_strategy=card_sel.get("strategy", "most_fails"),
            selected_period=card_sel.get("period", "today"),
            selected_suspended=card_sel.get("suspended", "exclude"),
        )
        self.webview.setHtml(html)
        logger.debug("StoryWebDialog loaded with %d cards", len(self.cards))

    def _on_bridge_cmd(self, cmd: str):
        """Handle pycmd() calls from JavaScript."""
        from .bridge_handler import dispatch_bridge_command

        logger.debug("StoryWebDialog bridge received: %s", cmd)
        dispatch_bridge_command(cmd, self.webview.eval, deck_id=self.deck_id)

    def closeEvent(self, event):
        """Clean up TTS temp files when dialog closes."""
        import os

        from .tts import cleanup_tts_files

        temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
        cleanup_tts_files(temp_dir)
        super().closeEvent(event)


def on_reviewer_context_menu(reviewer, menu) -> None:
    """Add 'Generate Short Story' to the reviewer's More menu.

    This hook is called when the user opens the More menu during review.
    """
    logger.debug("on_reviewer_context_menu: adding menu item")
    action = menu.addAction("Generate Short Story")
    qconnect(action.triggered, lambda: _generate_from_reviewer(reviewer))


def _generate_from_reviewer(reviewer) -> None:
    """Open story dialog for current deck from reviewer."""
    logger.debug("_generate_from_reviewer called")

    card = reviewer.card
    if not card:
        showInfo("No card is being reviewed.")
        return

    # Get deck ID from the current card
    deck_id = card.did
    logger.debug("Getting cards for deck_id: %s", deck_id)

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

    # Get cards for story generation using config defaults
    from .story_service import get_cards_for_story_with_strategy
    card_sel = config.get("card_selection", {})
    cards = get_cards_for_story_with_strategy(
        mw.col, config,
        strategy=card_sel.get("strategy", "most_fails"),
        period=card_sel.get("period", "today"),
        suspended=card_sel.get("suspended", "exclude"),
        deck_id=deck_id,
    )

    if not cards:
        showInfo("No problematic cards found for this deck.")
        return

    # Show dialog with cards - user clicks Generate button
    dialog = StoryWebDialog(mw, cards, deck_id=deck_id)
    dialog.exec()


def setup_reviewer_menu() -> None:
    """Register the hook for reviewer context menu."""
    gui_hooks.reviewer_will_show_context_menu.append(on_reviewer_context_menu)
    logger.debug("Reviewer menu hook registered")
