"""E2E tests for StoryWebDialog — exercises real Qt widgets and AnkiWebView.

Requires Anki runtime. Run with Anki's uv:
    /Applications/Anki.app/Contents/MacOS/uv run pytest e2e/ -v
"""

import json
from unittest.mock import patch

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QPushButton

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _close_dialog(dialog, qtbot) -> None:
    """Close dialog and process events to allow cleanup."""
    if dialog is not None and not pytest.importorskip("sip").isdeleted(dialog):
        if dialog.isVisible():
            dialog.close()
            QApplication.processEvents()


def _intercept_setHtml(webview):
    """Patch webview.setHtml to capture the HTML argument; returns the log list."""
    from aqt.webview import AnkiWebView
    log: list[str] = []
    original = AnkiWebView.setHtml

    def _capture(self, html, context=None):
        log.append(html)
        if context is None:
            original(self, html)
        else:
            original(self, html, context)

    webview.__class__.setHtml = _capture  # type: ignore[method-assign]
    webview._setHtml_log = log
    webview._setHtml_original = original
    return log


def _restore_setHtml(webview) -> None:
    if hasattr(webview, "_setHtml_original"):
        webview.__class__.setHtml = webview._setHtml_original


# ---------------------------------------------------------------------------
# Tests: dialog lifecycle
# ---------------------------------------------------------------------------

class TestStoryDialogLifecycle:
    def test_open_if_cards_returns_false_for_empty_deck(
        self, anki_mw, qtbot
    ) -> None:
        """open_if_cards() returns False for a deck with no notes."""
        from anki_short_story.story_dialog import StoryWebDialog

        empty_deck_id = anki_mw.col.decks.id("EmptyDeckE2E", create=True)
        result = StoryWebDialog.open_if_cards(anki_mw, empty_deck_id)
        assert result is False

    def test_open_if_cards_returns_true_with_mapped_cards(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """open_if_cards() returns True and dialog is visible when cards exist."""
        from anki_short_story.story_dialog import StoryWebDialog

        result = StoryWebDialog.open_if_cards(
            anki_mw, collection_with_cards["deck_id"]
        )
        assert result is True

        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)
        assert dialog.isVisible()

        dialog.close()
        QApplication.processEvents()

    def test_dialog_is_non_modal(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """StoryWebDialog is non-modal (setModal(False))."""
        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert not dialog.isModal()

        dialog.close()
        QApplication.processEvents()

    def test_dialog_html_contains_expected_ui_elements(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """HTML passed to the webview contains the story generator UI elements."""
        from anki_short_story.story_dialog import StoryWebDialog

        html_log: list[str] = []

        # Intercept at the AnkiWebView class level before the dialog is created
        from aqt.webview import AnkiWebView
        original_setHtml = AnkiWebView.setHtml

        def capturing_setHtml(self, html, context=None):
            html_log.append(html)
            if context is None:
                original_setHtml(self, html)
            else:
                original_setHtml(self, html, context)

        with patch.object(AnkiWebView, "setHtml", capturing_setHtml):
            StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])

        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert html_log, "setHtml was never called on the story dialog webview"
        html = html_log[-1]
        # The story generator template includes card words and/or a Generate button
        assert "Generate" in html or "Wort0" in html

        dialog.close()
        QApplication.processEvents()

    def test_close_button_hides_dialog(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """Clicking the Close QPushButton hides the dialog."""
        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        close_btn = next(
            (
                b
                for b in dialog.findChildren(QPushButton)
                if "close" in b.text().lower()
            ),
            None,
        )
        assert close_btn is not None, "Close button not found in dialog"

        QTest.mouseClick(close_btn, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: not dialog.isVisible(), timeout=2000)


# ---------------------------------------------------------------------------
# Tests: bridge commands
# ---------------------------------------------------------------------------

class TestStoryDialogBridgeCommands:
    def test_generate_story_command_calls_llm(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """generate_story pycmd triggers story generation (LLM is mocked)."""
        from anki_short_story.errors import LLMResult
        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        with patch("anki_short_story.llm.call_llm_v2") as mock_llm:
            mock_llm.return_value = LLMResult(content="Es war einmal.", error=None)

            card_ids = collection_with_cards["card_ids"][:3]
            dialog._on_bridge_cmd(f"generate_story:{json.dumps(card_ids)}")

            qtbot.waitUntil(lambda: mock_llm.called, timeout=5000)

        dialog.close()
        QApplication.processEvents()

    def test_refresh_cards_command_does_not_crash(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """refresh_cards pycmd completes without crashing."""
        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        dialog._on_bridge_cmd("refresh_cards:{}")
        QApplication.processEvents()

        dialog.close()
        QApplication.processEvents()


# ---------------------------------------------------------------------------
# Tests: detailed view mode
# ---------------------------------------------------------------------------

class TestDetailedViewMode:
    """Test detailed card view mode in story dialog."""

    ADDON_ID = "1000000001"

    def _set_config(self, anki_mw, overrides: dict) -> None:
        """Update add-on config with overrides."""
        config = anki_mw.addonManager.getConfig(self.ADDON_ID) or {}
        config.update(overrides)
        anki_mw.addonManager.writeConfig(self.ADDON_ID, config)

    def test_dialog_default_compact_mode(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """With default config, dialog renders compact word-tag pills, no card-table."""
        from aqt.webview import AnkiWebView

        from anki_short_story.story_dialog import StoryWebDialog

        html_log: list[str] = []
        original_setHtml = AnkiWebView.setHtml

        def capturing_setHtml(self, html, context=None):
            html_log.append(html)
            if context is None:
                original_setHtml(self, html)
            else:
                original_setHtml(self, html, context)

        with patch.object(AnkiWebView, "setHtml", capturing_setHtml):
            StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])

        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert html_log, "setHtml was never called"
        html = html_log[-1]
        assert 'class="word-tag"' in html
        assert '<table class="card-table"' not in html

        dialog.close()
        QApplication.processEvents()

    def test_dialog_detailed_mode_config(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """With card_view_mode=detailed, dialog renders table with all 3 fields."""
        from aqt.webview import AnkiWebView

        from anki_short_story.story_dialog import StoryWebDialog

        self._set_config(anki_mw, {"card_view_mode": "detailed"})

        html_log: list[str] = []
        original_setHtml = AnkiWebView.setHtml

        def capturing_setHtml(self, html, context=None):
            html_log.append(html)
            if context is None:
                original_setHtml(self, html)
            else:
                original_setHtml(self, html, context)

        with patch.object(AnkiWebView, "setHtml", capturing_setHtml):
            StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])

        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert html_log, "setHtml was never called"
        html = html_log[-1]
        assert '<table class="card-table"' in html
        # Table should have column headers
        assert "<th>" in html

        dialog.close()
        QApplication.processEvents()
        # Restore default config
        self._set_config(anki_mw, {"card_view_mode": "compact"})

    def test_toggle_view_mode_command_does_not_crash(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """toggle_view_mode pycmd completes without crashing."""
        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        dialog._on_bridge_cmd("toggle_view_mode")
        QApplication.processEvents()

        dialog.close()
        QApplication.processEvents()
        # Restore default
        self._set_config(anki_mw, {"card_view_mode": "compact"})

    def test_toggle_view_mode_persists_to_config(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """toggle_view_mode flips config value and persists it."""
        from anki_short_story.story_dialog import StoryWebDialog

        self._set_config(anki_mw, {"card_view_mode": "compact"})

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        dialog._on_bridge_cmd("toggle_view_mode")
        QApplication.processEvents()

        # Read config back
        config = anki_mw.addonManager.getConfig(self.ADDON_ID) or {}
        assert config.get("card_view_mode") == "detailed"

        dialog.close()
        QApplication.processEvents()
        # Restore default
        self._set_config(anki_mw, {"card_view_mode": "compact"})

    def test_detailed_mode_cards_json_includes_sentence(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """In detailed mode, card-data JSON includes the sentence field."""
        from aqt.webview import AnkiWebView

        from anki_short_story.story_dialog import StoryWebDialog

        self._set_config(anki_mw, {"card_view_mode": "detailed"})

        html_log: list[str] = []
        original_setHtml = AnkiWebView.setHtml

        def capturing_setHtml(self, html, context=None):
            html_log.append(html)
            if context is None:
                original_setHtml(self, html)
            else:
                original_setHtml(self, html, context)

        with patch.object(AnkiWebView, "setHtml", capturing_setHtml):
            StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])

        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert html_log
        html = html_log[-1]
        # The card-data JSON should include sentence field
        assert '"sentence"' in html

        dialog.close()
        QApplication.processEvents()
        self._set_config(anki_mw, {"card_view_mode": "compact"})

    def test_hobo_mode_detailed_view_renders_table(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """Hobo mode + detailed view renders table layout."""
        from aqt.webview import AnkiWebView

        from anki_short_story.story_dialog import StoryWebDialog

        self._set_config(anki_mw, {
            "card_view_mode": "detailed",
            "always_show_hobo_mode": True,
        })

        html_log: list[str] = []
        original_setHtml = AnkiWebView.setHtml

        def capturing_setHtml(self, html, context=None):
            html_log.append(html)
            if context is None:
                original_setHtml(self, html)
            else:
                original_setHtml(self, html, context)

        with patch.object(AnkiWebView, "setHtml", capturing_setHtml):
            StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])

        dialog = StoryWebDialog._instance
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert html_log
        html = html_log[-1]
        assert '<table class="card-table"' in html

        dialog.close()
        QApplication.processEvents()
        self._set_config(anki_mw, {
            "card_view_mode": "compact",
            "always_show_hobo_mode": False,
        })
