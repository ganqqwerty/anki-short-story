"""Story dialog — self-contained modal dialog for story generation.

Provides ``StoryWebDialog``, a modal ``QDialog`` with an ``AnkiWebView``
that renders the story generator UI.  Both ``congrats_page.py`` and
``reviewer_menu.py`` open this dialog via the convenience class method
``StoryWebDialog.open_if_cards(parent, deck_id)``.
"""

import logging

from aqt import mw
from aqt.qt import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, qconnect
from aqt.webview import AnkiWebView

from . import __version__
from .templates import render_template, safe_json_for_html

logger = logging.getLogger(__name__)


def _render_story_generator(
    cards: list[dict],
    tweaks: list[dict[str, str]] | None = None,
    tts_configured: str = "false",
    fsrs_enabled: bool = False,
    selected_strategy: str = "most_fails",
    selected_days_back: int = 0,
    selected_suspended: str = "exclude",
    clickable_words: str = "true",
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
        selected_days_back=selected_days_back,
        selected_suspended=selected_suspended,
        clickable_words=clickable_words,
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
        .story-word {{
            color: #1565c0;
            cursor: pointer;
            border-bottom: 1px dotted #90caf9;
        }}
        .story-word:hover {{
            background: #e3f2fd;
            border-bottom-color: #1565c0;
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

    def __init__(self, parent, deck_id: int, cards: list[dict]):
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

        # Footer: version label + Close button
        btn_layout = QHBoxLayout()
        version_label = QLabel(f"v{__version__}")
        version_label.setStyleSheet("color: gray; font-size: 11px;")
        btn_layout.addWidget(version_label)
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
        clickable_words = "true" if config.get("clickable_words_in_story", True) else "false"

        html = _render_story_generator(
            self.cards,
            tweaks=tweaks,
            tts_configured=tts_configured,
            fsrs_enabled=fsrs_enabled,
            selected_strategy=card_sel.get("strategy", "most_fails"),
            selected_days_back=card_sel.get("days_back", 0),
            selected_suspended=card_sel.get("suspended", "exclude"),
            clickable_words=clickable_words,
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

    @classmethod
    def open_if_cards(cls, parent, deck_id: int) -> bool:
        """Fetch cards for *deck_id*, open dialog if any exist.

        Reads config internally and calls
        ``get_cards_for_story_with_strategy()``.

        Returns ``True`` if the dialog was shown, ``False`` if no cards.
        """
        config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

        from .story_service import get_cards_for_story_with_strategy

        card_sel = config.get("card_selection", {})
        cards = get_cards_for_story_with_strategy(
            mw.col,
            config,
            strategy=card_sel.get("strategy", "most_fails"),
            days_back=card_sel.get("days_back", 0),
            suspended=card_sel.get("suspended", "exclude"),
            deck_id=deck_id,
        )

        if not cards:
            return False

        dialog = cls(parent, deck_id, cards)
        dialog.exec()
        return True
