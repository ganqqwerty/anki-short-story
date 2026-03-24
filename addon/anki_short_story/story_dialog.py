"""Story dialog — self-contained modal dialog for story generation.

Provides ``StoryWebDialog``, a modal ``QDialog`` with an ``AnkiWebView``
that renders the story generator UI.  Both ``congrats_page.py`` and
``reviewer_menu.py`` open this dialog via the convenience class method
``StoryWebDialog.open_if_cards(parent, deck_id)``.
"""

from __future__ import annotations

import logging

from aqt import mw
from aqt.qt import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, qconnect
from aqt.webview import AnkiWebView

from ._version import __version__
from .templates import render_template, safe_json_for_html

logger = logging.getLogger(__name__)


def _is_dark_theme() -> bool:
    """Detect if Anki is using dark theme.

    Returns:
        True if dark theme is active, False otherwise.
    """
    try:
        # Anki 25.09+ has theme_manager with night_mode attribute
        from aqt.theme import theme_manager
        if hasattr(theme_manager, 'night_mode'):
            return bool(theme_manager.night_mode)
    except Exception:
        pass

    # Fallback: check palette brightness
    try:
        palette = mw.app.palette()
        bg_color = palette.color(palette.ColorRole.Window)
        # If background is dark (low lightness), it's a dark theme
        return bool(bg_color.lightness() < 128)
    except Exception:
        pass

    # Default to light theme if detection fails
    return False


def _render_story_generator(
    cards: list[dict],  # NOSONAR
    tweaks: list[dict[str, str]] | None = None,
    tts_configured: str = "false",
    fsrs_enabled: bool = False,
    selected_strategy: str = "most_fails",
    selected_days_back: int = 0,
    selected_suspended: str = "exclude",
    selected_limit: int = 10,
    clickable_words: str = "true",
    card_view_mode: str = "compact",
    hobo_mode: bool = False,
    hobo_reason: str = "",
    hobo_prompt: str = "",
    hobo_provider_urls: list | None = None,
    hobo_prompt_too_long: bool = False,
    hobo_prompt_length: int = 0,
    hobo_video_url: str = "",
    unmapped_note_types: list[str] | None = None,
) -> str:
    """Render the complete story generator UI for use in a standalone webview.

    Wraps the story_generator template in a full HTML document suitable
    for loading directly into an AnkiWebView.
    """
    logger.debug("_render_story_generator: card_count=%d", len(cards))
    if tweaks is None:
        tweaks = []

    # Detect dark mode
    is_dark = _is_dark_theme()

    cards_json = safe_json_for_html([{
        "card_id": c["card_id"],
        "word": c["word"],
        "definition": c["definition"],
        "sentence": c.get("sentence", ""),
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
        selected_limit=selected_limit,
        clickable_words=clickable_words,
        card_view_mode=card_view_mode,
        # Hobo Mode variables
        hobo_mode=hobo_mode,
        hobo_reason=hobo_reason,
        hobo_prompt=hobo_prompt,
        hobo_provider_urls=hobo_provider_urls or [],
        hobo_prompt_too_long=hobo_prompt_too_long,
        hobo_prompt_length=hobo_prompt_length,
        hobo_video_url=hobo_video_url,
        # Error messaging
        unmapped_note_types=unmapped_note_types or [],
        # Theme
        is_dark_mode=is_dark,
    )

    logger.debug("_render_story_generator: html_length=%d", len(content))
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        /* CSS Variables for Light/Dark Mode */
        :root {{
            --bg-primary: #ffffff;
            --bg-secondary: #f8f9fa;
            --bg-tertiary: #fafafa;
            --text-primary: #1a1a1a;
            --text-secondary: #666;
            --border-color: #e0e0e0;
            --border-light: #ccc;
            --link-color: #1565c0;
            --link-hover-bg: #e3f2fd;
            --link-border: #90caf9;
            --button-primary: #28a745;
            --button-primary-hover: #218838;
            --button-secondary: #007bff;
            --button-secondary-hover: #0056b3;
            --hobo-bg: #f0f8ff;
            --hobo-border: #4a90e2;
            --hobo-text: #2c5aa0;
            --warning-bg: #fff3cd;
            --warning-border: #ffc107;
            --warning-text: #856404;
        }}

        {"" if not is_dark else """
        /* Dark Mode Variables */
        :root {{
            --bg-primary: #1e1e1e;
            --bg-secondary: #2d2d2d;
            --bg-tertiary: #252525;
            --text-primary: #e0e0e0;
            --text-secondary: #b0b0b0;
            --border-color: #404040;
            --border-light: #555;
            --link-color: #64b5f6;
            --link-hover-bg: #1e3a5f;
            --link-border: #4a90e2;
            --button-primary: #4caf50;
            --button-primary-hover: #66bb6a;
            --button-secondary: #2196f3;
            --button-secondary-hover: #42a5f5;
            --hobo-bg: #1e2a3a;
            --hobo-border: #3a5a7a;
            --hobo-text: #64b5f6;
            --warning-bg: #4a3c1a;
            --warning-border: #8b6f1a;
            --warning-text: #ffd54f;
        }}
        """}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            padding: 16px;
            margin: 0;
            line-height: 1.5;
            background: var(--bg-primary);
            color: var(--text-primary);
        }}
        .story-header {{
            margin-bottom: 24px;
            padding-bottom: 16px;
            border-bottom: 2px solid var(--border-color);
        }}
        .story-header h2 {{
            margin: 0 0 12px 0;
            font-size: 24px;
            color: var(--text-primary);
        }}
        .story-header .preamble {{
            margin: 0;
            font-size: 14px;
            color: var(--text-secondary);
            line-height: 1.6;
        }}
        .story-word {{
            color: var(--link-color);
            cursor: pointer;
            border-bottom: 1px dotted var(--link-border);
        }}
        .story-word:hover {{
            background: var(--link-hover-bg);
            border-bottom-color: var(--link-color);
        }}
        /* Hobo Mode styles */
        .hobo-banner {{
            background: var(--hobo-bg);
            border: 2px solid var(--hobo-border);
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 32px;
        }}
        .hobo-banner h3 {{
            margin-top: 0;
            color: var(--hobo-text);
        }}
        .video-container {{
            position: relative;
            padding-bottom: 56.25%; /* 16:9 aspect ratio */
            height: 0;
            overflow: hidden;
            margin-top: 15px;
        }}
        .video-container iframe {{
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
        }}
        .prompt-section h4 {{
            margin-bottom: 8px;
            color: var(--text-primary);
        }}
        .prompt-display {{
            width: 100%;
            min-height: 200px;
            font-family: monospace;
            font-size: 13px;
            padding: 10px;
            border: 1px solid var(--border-light);
            border-radius: 4px;
            resize: vertical;
            background: var(--bg-tertiary);
            color: var(--text-primary);
        }}
        .primary-button {{
            background: var(--button-primary);
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 14px;
        }}
        .primary-button:hover {{
            background: var(--button-primary-hover);
        }}
        .warning-message {{
            background: var(--warning-bg);
            border: 1px solid var(--warning-border);
            color: var(--warning-text);
            padding: 10px;
            border-radius: 4px;
        }}
        .provider-button {{
            display: block;
            padding: 12px 20px;
            background: var(--hobo-border);
            color: white;
            text-decoration: none;
            border-radius: 6px;
            transition: background 0.2s;
        }}
        .provider-button:hover {{
            background: var(--link-color);
        }}
        .provider-note {{
            display: block;
            font-size: 11px;
            color: var(--text-secondary);
            margin-top: 5px;
        }}
        .settings-button {{
            background: var(--button-secondary);
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            font-size: 14px;
            cursor: pointer;
            margin-top: 12px;
        }}
        .settings-button:hover {{
            background: var(--button-secondary-hover);
        }}
        /* Detailed card table */
        .card-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 8px;
            font-size: 14px;
        }}
        .card-table th, .card-table td {{
            padding: 6px 10px;
            border-bottom: 1px solid var(--border-color);
            text-align: left;
            vertical-align: top;
        }}
        .card-table th {{
            font-size: 12px;
            color: var(--text-secondary);
            font-weight: 500;
        }}
        .cell-foldable {{
            max-height: 4.5em;
            overflow: hidden;
            position: relative;
        }}
        .cell-foldable[data-expanded="true"] {{
            max-height: none;
        }}
        .cell-foldable .fold-toggle {{
            display: none;
            position: absolute;
            bottom: 0;
            right: 0;
            padding: 0 4px;
            background: linear-gradient(to right, transparent, var(--bg-primary) 40%);
            color: var(--text-secondary);
            cursor: pointer;
            font-size: 12px;
        }}
        .cell-foldable.overflows .fold-toggle {{
            display: inline;
        }}
        .cell-foldable[data-expanded="true"] .fold-toggle {{
            position: static;
            background: none;
            display: inline;
        }}
        .card-table .word-link {{
            color: var(--link-color);
            cursor: pointer;
            text-decoration: none;
            font-weight: 500;
        }}
        .card-table .word-link:hover {{
            text-decoration: underline;
        }}
        .card-table .remove-btn {{
            background: none;
            border: none;
            cursor: pointer;
            font-size: 14px;
            color: #999;
            padding: 2px 4px;
        }}
        .card-table .remove-btn:hover {{
            color: #d32f2f;
        }}
    </style>
</head>
<body>
{content}
</body>
</html>"""


class StoryWebDialog(QDialog):
    """Non-modal dialog with webview to display story generator UI.

    Uses the same story_generator.html template as the congrats page,
    providing identical interactive functionality (word tags, generate button, etc.).

    Singleton tracking ensures only one instance is open at a time.
    """

    _instance: "StoryWebDialog" | None = None

    def __init__(self, parent, deck_id: int, cards: list[dict], unmapped_note_types: list[str] | None = None):
        super().__init__(parent)
        self.cards = cards
        self.deck_id = deck_id
        self.unmapped_note_types = unmapped_note_types or []

        # Get deck name for dynamic title
        from .db_helpers import get_deck_name
        deck_name = get_deck_name(mw.col, deck_id)
        self.setWindowTitle(f"Generating Short Story for the Deck {deck_name}")

        self.setMinimumSize(900, 700)
        self.setModal(False)  # Non-modal allows switching to Anki while dialog is open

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

    def _load_ui(self):  # NOSONAR
        """Render and load the story generator template."""
        from . import hobo_mode
        from .card_strategies import is_fsrs_enabled
        from .story_service import (
            DEFAULT_PROMPT,
            build_variable_context,
            render_story_prompt,
        )

        config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

        # Detect Hobo Mode
        hobo_state = hobo_mode.is_hobo_mode_active(config)

        # Common variables
        fsrs_enabled = is_fsrs_enabled(mw.col, self.deck_id)
        card_sel = config.get("card_selection", {})
        card_view_mode = config.get("card_view_mode", "compact")

        if hobo_state.active:
            # HOBO MODE RENDERING

            # Get prompt template and render it
            template_str = config.get("llm", {}).get("prompt_template", "")
            if not template_str:
                # Fallback to default prompt if empty
                template_str = DEFAULT_PROMPT

            variable_context = build_variable_context(config)
            rendered_prompt = render_story_prompt(self.cards, template_str, extra_context=variable_context)

            if not rendered_prompt:
                # Template rendering failed
                rendered_prompt = (
                    "Error: Invalid prompt template. Please check your settings.\n\n"
                    "Your template has syntax errors or uses undefined variables. "
                    "Go to Settings > AI tab to fix your prompt template."
                )
                provider_urls: list = []
                prompt_too_long = False
                prompt_length = 0
            elif not self.cards:
                # No cards available
                rendered_prompt = (
                    "No cards available matching your filters.\n\n"
                    "Try adjusting the card selection settings:\n"
                    "- Increase 'Days back' to include more cards\n"
                    "- Change strategy to 'most_fails'\n"
                    "- Enable 'Include' for suspended cards"
                )
                provider_urls = []
                prompt_too_long = False
                prompt_length = 0
            else:
                # Normal hobo mode flow
                provider_urls = hobo_mode.generate_provider_urls(rendered_prompt)
                prompt_too_long, prompt_length = hobo_mode.is_prompt_too_long(rendered_prompt)

            # Render Hobo Mode UI
            html = _render_story_generator(
                self.cards,
                tweaks=[],  # No tweaks in Hobo Mode
                tts_configured="false",  # No TTS in Hobo Mode
                fsrs_enabled=fsrs_enabled,
                selected_strategy=card_sel.get("strategy", "most_fails"),
                selected_days_back=card_sel.get("days_back", 0),
                selected_suspended=card_sel.get("suspended", "exclude"),
                selected_limit=card_sel.get("limit", 10),
                clickable_words="false",  # No clickable words in Hobo Mode
                card_view_mode=card_view_mode,
                hobo_mode=True,
                hobo_reason=hobo_state.reason,
                hobo_prompt=rendered_prompt,
                hobo_provider_urls=provider_urls,
                hobo_prompt_too_long=prompt_too_long,
                hobo_prompt_length=prompt_length,
                hobo_video_url="https://www.youtube.com/embed/dQw4w9WgXcQ",  # Placeholder
                unmapped_note_types=self.unmapped_note_types,
            )
        else:
            # NORMAL MODE RENDERING (existing logic)
            tweaks = config.get("tweaks", [])

            # Check if TTS is configured
            tts_config = config.get("tts", {})
            tts_provider = tts_config.get("provider", "")
            tts_has_key = bool(tts_config.get(tts_provider, {}).get("api_key", "")) if tts_provider else False
            tts_configured = "true" if (tts_provider and tts_has_key) else "false"

            clickable_words = "true" if config.get("clickable_words_in_story", True) else "false"

            html = _render_story_generator(
                self.cards,
                tweaks=tweaks,
                tts_configured=tts_configured,
                fsrs_enabled=fsrs_enabled,
                selected_strategy=card_sel.get("strategy", "most_fails"),
                selected_days_back=card_sel.get("days_back", 0),
                selected_suspended=card_sel.get("suspended", "exclude"),
                selected_limit=card_sel.get("limit", 10),
                clickable_words=clickable_words,
                card_view_mode=card_view_mode,
                hobo_mode=False,
                unmapped_note_types=self.unmapped_note_types,
            )

        self.webview.setHtml(html)
        logger.debug("StoryWebDialog loaded with %d cards (hobo_mode=%s)", len(self.cards), hobo_state.active)

    def _on_bridge_cmd(self, cmd: str):
        """Handle pycmd() calls from JavaScript."""
        from .story_dialog_commands import handle_story_command

        logger.debug("StoryWebDialog bridge received: %s", cmd)
        handle_story_command(cmd, self.webview.eval, deck_id=self.deck_id)

    def closeEvent(self, event):
        """Clean up TTS temp files and clear singleton instance when dialog closes."""
        import os

        from .tts import cleanup_tts_files

        temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
        cleanup_tts_files(temp_dir)

        # Clear singleton instance
        if StoryWebDialog._instance is self:
            StoryWebDialog._instance = None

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
        cards, unmapped_note_types = get_cards_for_story_with_strategy(
            mw.col,
            config,
            strategy=card_sel.get("strategy", "most_fails"),
            days_back=card_sel.get("days_back", 0),
            suspended=card_sel.get("suspended", "exclude"),
            deck_id=deck_id,
        )

        # Show dialog if there are cards OR unmapped note types to report
        if not cards and not unmapped_note_types:
            return False

        # Close existing instance if open (singleton pattern)
        if cls._instance is not None:
            cls._instance.close()
            cls._instance = None

        dialog = cls(parent, deck_id, cards, unmapped_note_types)
        cls._instance = dialog  # Track singleton instance

        dialog.showMaximized()  # Start maximized instead of normal size
        dialog.raise_()  # Bring to front
        dialog.activateWindow()  # Give focus
        return True
