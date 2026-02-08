"""
Reviewer menu integration — adds 'Generate Short Story' to the reviewer's More menu.

This module provides the UI for generating stories during card review.
It uses the same story generator template as the congrats page for consistent UX.
The core story generation logic is in story_service.py.
"""

import html as html_module
import json
import logging
import threading

from aqt import mw, gui_hooks
from aqt.qt import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    qconnect,
)
from aqt.utils import showInfo
from aqt.webview import AnkiWebView

logger = logging.getLogger(__name__)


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
        from .templates import render_story_generator

        config = mw.addonManager.getConfig(__name__.split('.')[0])
        tweaks = (config or {}).get("tweaks", [])

        html = render_story_generator(self.cards, tweaks=tweaks)
        self.webview.setHtml(html)
        logger.debug("StoryWebDialog loaded with %d cards", len(self.cards))

    def _on_bridge_cmd(self, cmd: str):
        """Handle pycmd() calls from JavaScript."""
        logger.debug("StoryWebDialog bridge received: %s", cmd)

        if cmd.startswith("generate_story:"):
            self._handle_generate(cmd)
        elif cmd.startswith("tweak_story:"):
            self._handle_tweak(cmd)
        elif cmd.startswith("open_browser:"):
            try:
                card_id = int(cmd[len("open_browser:"):])
                self._open_browser(card_id)
            except ValueError:
                pass
        return None

    def _handle_generate(self, cmd: str):
        """Generate story in background thread, update webview on complete."""
        card_ids_json = cmd[len("generate_story:"):]
        logger.debug("StoryWebDialog generating story for: %s", card_ids_json)

        try:
            card_ids = json.loads(card_ids_json)
        except json.JSONDecodeError as e:
            logger.debug("JSON decode error: %s", e)
            return

        config = mw.addonManager.getConfig(__name__.split('.')[0])

        def _background():
            from .story_service import generate_story

            logger.debug("Starting background story generation from dialog, deck_id=%s", self.deck_id)
            story, prompt, error = generate_story(mw.col, config, deck_id=self.deck_id, card_ids=card_ids)
            logger.debug("Story generation complete: story=%s, error=%s", story is not None, error)

            def _update():
                if error:
                    self.webview.eval(
                        f"document.getElementById('story-status').innerText = 'Error: {error}';"
                        "onStoryComplete(false);"
                    )
                elif story:
                    escaped_story = html_module.escape(story)
                    messages = [
                        {"role": "user", "content": prompt or ""},
                        {"role": "assistant", "content": story}
                    ]
                    messages_json = json.dumps(messages)

                    self.webview.eval(
                        f"document.getElementById('story-status').innerText = '';"
                        f"document.getElementById('story-result').innerHTML = {json.dumps(escaped_story)};"
                        f"window.storyConversation = {messages_json};"
                        "onStoryComplete(true);"
                    )

            mw.taskman.run_on_main(_update)

        threading.Thread(target=_background, daemon=True).start()

    def _handle_tweak(self, cmd: str):
        """Refine story using conversation history in background thread."""
        payload_json = cmd[len("tweak_story:"):]
        logger.debug("StoryWebDialog tweak_story: %s", payload_json)

        try:
            payload = json.loads(payload_json)
        except json.JSONDecodeError as e:
            logger.debug("JSON decode error for tweak_story: %s", e)
            return

        conversation = payload.get("conversation", [])
        tweak_prompt = payload.get("tweak_prompt", "")

        if not conversation or not tweak_prompt:
            return

        config = mw.addonManager.getConfig(__name__.split('.')[0])

        def _background():
            from .story_service import refine_story

            story, updated_conversation, error = refine_story(config, conversation, tweak_prompt)

            def _update():
                if error:
                    self.webview.eval(
                        f"document.getElementById('story-status').innerText = 'Error: {error}';"
                        "onStoryComplete(false);"
                    )
                elif story:
                    escaped_story = html_module.escape(story)
                    messages_json = json.dumps(updated_conversation)

                    self.webview.eval(
                        f"document.getElementById('story-status').innerText = '';"
                        f"document.getElementById('story-result').innerHTML = {json.dumps(escaped_story)};"
                        f"window.storyConversation = {messages_json};"
                        "onStoryComplete(true);"
                    )

            mw.taskman.run_on_main(_update)

        threading.Thread(target=_background, daemon=True).start()

    def _open_browser(self, card_id: int):
        """Open browser filtered to specific card."""
        from aqt.browser import Browser

        browser = Browser(mw, search=(f"cid:{card_id}",))
        browser.show()


def on_reviewer_context_menu(reviewer, menu) -> None:
    """Add 'Generate Short Story' to the reviewer's More menu.

    This hook is called when the user opens the More menu during review.
    """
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

    config = mw.addonManager.getConfig(__name__.split('.')[0])

    # Get cards for story generation
    from .story_service import get_cards_for_story
    cards = get_cards_for_story(mw.col, config, deck_id=deck_id)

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
