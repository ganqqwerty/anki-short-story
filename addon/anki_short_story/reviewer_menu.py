"""
Reviewer menu integration — adds 'Generate Short Story' to the reviewer's More menu.

This module provides the UI for generating stories during card review.
The core story generation logic is in story_service.py.
"""

import logging
import threading

from aqt import mw, gui_hooks
from aqt.qt import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QTextEdit,
    QPushButton,
    qconnect,
)
from aqt.utils import showInfo

logger = logging.getLogger(__name__)


class StoryDialog(QDialog):
    """Modal dialog to display generated story."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Short Story")
        self.setMinimumSize(600, 450)
        self.setModal(True)

        layout = QVBoxLayout(self)

        # Status label
        self.status_label = QLabel("Generating story...")
        self.status_label.setStyleSheet("font-weight: bold; color: #555;")
        layout.addWidget(self.status_label)

        # Story text area
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setStyleSheet("font-size: 14px; line-height: 1.5;")
        layout.addWidget(self.text_edit)

        # Button row
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.close_btn = QPushButton("Close")
        qconnect(self.close_btn.clicked, self.close)
        button_layout.addWidget(self.close_btn)

        layout.addLayout(button_layout)

    def set_loading(self):
        """Show loading state."""
        self.status_label.setText("Generating story...")
        self.status_label.setStyleSheet("font-weight: bold; color: #555;")
        self.text_edit.clear()

    def set_story(self, story: str):
        """Display the generated story."""
        self.status_label.setText("Story generated!")
        self.status_label.setStyleSheet("font-weight: bold; color: #2e7d32;")
        self.text_edit.setPlainText(story)

    def set_error(self, error: str):
        """Display an error message."""
        self.status_label.setText(f"Error: {error}")
        self.status_label.setStyleSheet("font-weight: bold; color: #c62828;")


def on_reviewer_context_menu(reviewer, menu) -> None:
    """Add 'Generate Short Story' to the reviewer's More menu.

    This hook is called when the user opens the More menu during review.
    """
    action = menu.addAction("Generate Short Story")
    qconnect(action.triggered, lambda: _generate_from_reviewer(reviewer))


def _generate_from_reviewer(reviewer) -> None:
    """Generate story for current deck from reviewer."""
    print("[AnkiStory] _generate_from_reviewer called")

    card = reviewer.card
    if not card:
        showInfo("No card is being reviewed.")
        return

    # Get deck ID from the current card
    deck_id = card.did
    print(f"[AnkiStory] Generating story for deck_id: {deck_id}")

    config = mw.addonManager.getConfig(__name__.split('.')[0])

    # Show dialog
    dialog = StoryDialog(mw)
    dialog.set_loading()
    dialog.show()

    def _background():
        from .story_service import generate_story

        print("[AnkiStory] Starting background story generation from reviewer")
        story, error = generate_story(mw.col, config, deck_id=deck_id)
        print(f"[AnkiStory] Story generation complete: story={story is not None}, error={error}")

        def _update():
            if error:
                dialog.set_error(error)
            else:
                dialog.set_story(story)

        mw.taskman.run_on_main(_update)

    threading.Thread(target=_background, daemon=True).start()


def setup_reviewer_menu() -> None:
    """Register the hook for reviewer context menu."""
    gui_hooks.reviewer_will_show_context_menu.append(on_reviewer_context_menu)
    print("[AnkiStory] Reviewer menu hook registered")
