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

from e2e.helpers import wait_for_js_condition

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _close_dialog(dialog, qtbot) -> None:
    """Close dialog and process events to allow cleanup."""
    if dialog is not None and not pytest.importorskip("sip").isdeleted(dialog):
        if dialog.isVisible():
            dialog.close()
            QApplication.processEvents()


def _capture_html(anki_mw, collection_with_cards):
    """Open story dialog and capture the HTML passed to setHtml."""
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

    return html_log, StoryWebDialog.current()


def _extract_initial_state(html: str) -> dict:
    """Extract __INITIAL_STATE__ JSON from the rendered HTML."""
    marker = "window.__INITIAL_STATE__ = "
    start = html.index(marker) + len(marker)
    # Find the closing </script> after the marker
    end = html.index(";</script>", start)
    json_str = html[start:end].replace("<\\/script>", "</script>")
    return json.loads(json_str)


# ---------------------------------------------------------------------------
# Tests: dialog lifecycle
# ---------------------------------------------------------------------------

class TestStoryDialogLifecycle:
    def test_open_if_cards_opens_for_empty_deck(
        self, anki_mw, qtbot
    ) -> None:
        """open_if_cards() opens the dialog even when no cards match initially."""
        from anki_short_story.story_dialog import StoryWebDialog

        empty_deck_id = anki_mw.col.decks.id("EmptyDeckE2E", create=True)
        result = StoryWebDialog.open_if_cards(anki_mw, empty_deck_id)
        assert result is True

        dialog = StoryWebDialog.current()
        assert dialog is not None
        qtbot.addWidget(dialog)
        assert dialog.isVisible()
        assert dialog.cards == []

        dialog.close()
        QApplication.processEvents()

    def test_open_if_cards_returns_true_with_mapped_cards(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """open_if_cards() returns True and dialog is visible when cards exist."""
        from anki_short_story.story_dialog import StoryWebDialog

        result = StoryWebDialog.open_if_cards(
            anki_mw, collection_with_cards["deck_id"]
        )
        assert result is True

        dialog = StoryWebDialog.current()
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
        dialog = StoryWebDialog.current()
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert not dialog.isModal()

        dialog.close()
        QApplication.processEvents()

    def test_dialog_html_contains_svelte_app(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """HTML passed to the webview contains the Svelte app mount point and initial state."""
        html_log, dialog = _capture_html(anki_mw, collection_with_cards)
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert html_log, "setHtml was never called on the story dialog webview"
        html = html_log[-1]
        assert '<div id="app">' in html
        assert "__INITIAL_STATE__" in html

        state = _extract_initial_state(html)
        assert "cards" in state
        assert "config" in state
        assert "hobo_mode" in state

        dialog.close()
        QApplication.processEvents()

    def test_close_button_hides_dialog(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """Clicking the Close QPushButton hides the dialog."""
        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog.current()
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
        """async_cmd generate_story triggers story generation (LLM is mocked)."""
        from anki_short_story.errors import LLMResult
        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog.current()
        assert dialog is not None
        qtbot.addWidget(dialog)

        with patch("anki_short_story.llm.call_llm_v2") as mock_llm:
            mock_llm.return_value = LLMResult(content="Es war einmal.", error=None)

            card_ids = collection_with_cards["card_ids"][:3]
            cmd = json.dumps({"id": "test-gen", "op": "generate_story", "payload": {"card_ids": card_ids}})
            dialog.dispatch_bridge_command(f"async_cmd:{cmd}")

            qtbot.waitUntil(lambda: mock_llm.called, timeout=5000)

        dialog.close()
        QApplication.processEvents()

    def test_refresh_cards_command_does_not_crash(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """async_cmd refresh_cards completes without crashing."""
        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog.current()
        assert dialog is not None
        qtbot.addWidget(dialog)

        cmd = json.dumps({"id": "test-ref", "op": "refresh_cards", "payload": {}})
        dialog.dispatch_bridge_command(f"async_cmd:{cmd}")
        QApplication.processEvents()

        dialog.close()
        QApplication.processEvents()

    def test_days_back_input_refreshes_visible_cards_immediately(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """Typing in Days back should refresh the story-window card list."""
        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog.current()
        assert dialog is not None
        qtbot.addWidget(dialog)

        wait_for_js_condition(
            dialog,
            "document.querySelector('[data-testid=\"card-tags\"]') !== null",
            timeout=3.0,
        )

        with patch(
            "anki_short_story.story_service.get_cards_for_story_with_strategy",
            return_value=(
                [
                    {
                        "card_id": 777,
                        "word": "Katze",
                        "definition": "cat",
                        "sentence": "Die Katze schlaeft.",
                        "again_count": 2,
                    }
                ],
                [],
            ),
        ) as mock_refresh:
            dialog.run_js(
                """
                const label = Array.from(document.querySelectorAll('label'))
                  .find((el) => el.textContent?.includes('Days back'));
                const input = label?.querySelector('input');
                if (input) {
                  input.value = '7';
                  input.dispatchEvent(new Event('input', { bubbles: true }));
                }
                """
            )

            qtbot.waitUntil(lambda: mock_refresh.called, timeout=2000)

        words = wait_for_js_condition(
            dialog,
            """
            Array.from(
              document.querySelectorAll('[data-testid="card-tags"] > span > button:first-child')
            ).map((btn) => btn.textContent?.trim()).join(',')
            """,
            predicate=lambda value: value == "Katze",
            timeout=3.0,
        )
        assert words == "Katze"

        dialog.close()
        QApplication.processEvents()


# ---------------------------------------------------------------------------
# Tests: initial state and view modes
# ---------------------------------------------------------------------------

class TestDetailedViewMode:
    """Test view mode configuration in story dialog initial state."""

    ADDON_ID = "1000000001"

    def _set_config(self, anki_mw, overrides: dict) -> None:
        """Update add-on config with overrides."""
        config = anki_mw.addonManager.getConfig(self.ADDON_ID) or {}
        config.update(overrides)
        anki_mw.addonManager.writeConfig(self.ADDON_ID, config)

    def test_dialog_default_compact_mode(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """With default config, initial state has card_view_mode=compact."""
        html_log, dialog = _capture_html(anki_mw, collection_with_cards)
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert html_log
        state = _extract_initial_state(html_log[-1])
        assert state["config"]["card_view_mode"] == "compact"

        dialog.close()
        QApplication.processEvents()

    def test_dialog_detailed_mode_config(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """With card_view_mode=detailed, initial state reflects that."""
        self._set_config(anki_mw, {"card_view_mode": "detailed"})

        html_log, dialog = _capture_html(anki_mw, collection_with_cards)
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert html_log
        state = _extract_initial_state(html_log[-1])
        assert state["config"]["card_view_mode"] == "detailed"

        dialog.close()
        QApplication.processEvents()
        self._set_config(anki_mw, {"card_view_mode": "compact"})

    def test_toggle_view_mode_command_does_not_crash(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """toggle_view_mode pycmd completes without crashing."""
        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog.current()
        assert dialog is not None
        qtbot.addWidget(dialog)

        dialog.dispatch_bridge_command("toggle_view_mode")
        QApplication.processEvents()

        dialog.close()
        QApplication.processEvents()
        self._set_config(anki_mw, {"card_view_mode": "compact"})

    def test_toggle_view_mode_persists_to_config(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """toggle_view_mode flips config value and persists it."""
        from anki_short_story.story_dialog import StoryWebDialog

        self._set_config(anki_mw, {"card_view_mode": "compact"})

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog.current()
        assert dialog is not None
        qtbot.addWidget(dialog)

        dialog.dispatch_bridge_command("toggle_view_mode")
        QApplication.processEvents()

        config = anki_mw.addonManager.getConfig(self.ADDON_ID) or {}
        assert config.get("card_view_mode") == "detailed"

        dialog.close()
        QApplication.processEvents()
        self._set_config(anki_mw, {"card_view_mode": "compact"})

    def test_initial_state_cards_include_sentence(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """Initial state card data includes the sentence field."""
        html_log, dialog = _capture_html(anki_mw, collection_with_cards)
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert html_log
        state = _extract_initial_state(html_log[-1])
        assert len(state["cards"]) > 0
        # Every card should have the sentence field
        for card in state["cards"]:
            assert "sentence" in card

        dialog.close()
        QApplication.processEvents()

    def test_hobo_mode_initial_state(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """Hobo mode active in initial state when always_show_hobo_mode=True."""
        self._set_config(anki_mw, {
            "card_view_mode": "detailed",
            "always_show_hobo_mode": True,
        })

        html_log, dialog = _capture_html(anki_mw, collection_with_cards)
        assert dialog is not None
        qtbot.addWidget(dialog)

        assert html_log
        state = _extract_initial_state(html_log[-1])
        assert state["hobo_mode"]["active"] is True
        assert state["config"]["card_view_mode"] == "detailed"

        dialog.close()
        QApplication.processEvents()
        self._set_config(anki_mw, {
            "card_view_mode": "compact",
            "always_show_hobo_mode": False,
        })


# ---------------------------------------------------------------------------
# Tests: settings round-trip reload
# ---------------------------------------------------------------------------

class TestSettingsRoundTripReload:
    """Verify the story dialog reloads after settings dialog closes."""

    ADDON_ID = "1000000001"

    def _set_config(self, anki_mw, overrides: dict) -> None:
        config = anki_mw.addonManager.getConfig(self.ADDON_ID) or {}
        config.update(overrides)
        anki_mw.addonManager.writeConfig(self.ADDON_ID, config)

    def test_story_reloads_after_settings_close(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """Opening settings and closing reloads the story dialog HTML."""
        from aqt.webview import AnkiWebView

        from anki_short_story.story_dialog import StoryWebDialog

        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
        dialog = StoryWebDialog.current()
        assert dialog is not None
        qtbot.addWidget(dialog)

        # Track setHtml calls after initial load
        reload_calls: list[str] = []
        original_setHtml = AnkiWebView.setHtml

        def capturing_setHtml(self, html, context=None):
            reload_calls.append(html)
            if context is None:
                original_setHtml(self, html)
            else:
                original_setHtml(self, html, context)

        # Mock SettingsDialog.exec to return immediately (simulates save/cancel)
        with (
            patch.object(AnkiWebView, "setHtml", capturing_setHtml),
            patch("anki_short_story.settings.SettingsDialog"),
        ):
            dialog.dispatch_bridge_command("open_settings")
            # The command is deferred via QTimer.singleShot(0, ...)
            QApplication.processEvents()
            qtbot.waitUntil(lambda: len(reload_calls) > 0, timeout=3000)

        assert len(reload_calls) >= 1, "Story dialog should have been reloaded"
        assert "window.__INITIAL_STATE__" in reload_calls[-1]

        dialog.close()
        QApplication.processEvents()

    def test_unmapped_warning_clears_after_mapping_in_settings(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """Unmapped note types warning disappears after mapping in settings."""
        from aqt.webview import AnkiWebView

        from anki_short_story.story_dialog import StoryWebDialog

        model_id = collection_with_cards["model_id"]

        # Remove mappings so note type appears unmapped
        config = anki_mw.addonManager.getConfig(self.ADDON_ID) or {}
        saved_mapping = config["mappings"].pop(model_id, None)
        anki_mw.addonManager.writeConfig(self.ADDON_ID, config)

        try:
            StoryWebDialog.open_if_cards(
                anki_mw, collection_with_cards["deck_id"],
            )
            dialog = StoryWebDialog.current()
            assert dialog is not None
            qtbot.addWidget(dialog)

            # Verify unmapped warning is present in initial state
            assert len(dialog.unmapped_note_types) > 0
            assert "TestLang" in dialog.unmapped_note_types

            # Simulate: user maps the note type in settings, saves, dialog closes
            # Restore mappings in config (as if user did it in settings UI)
            config = anki_mw.addonManager.getConfig(self.ADDON_ID) or {}
            config["mappings"][model_id] = saved_mapping
            anki_mw.addonManager.writeConfig(self.ADDON_ID, config)

            # Track the reloaded HTML
            reload_calls: list[str] = []
            original_setHtml = AnkiWebView.setHtml

            def capturing_setHtml(self, html, context=None):
                reload_calls.append(html)
                if context is None:
                    original_setHtml(self, html)
                else:
                    original_setHtml(self, html, context)

            with (
                patch.object(AnkiWebView, "setHtml", capturing_setHtml),
                patch("anki_short_story.settings.SettingsDialog"),
            ):
                dialog.dispatch_bridge_command("open_settings")
                QApplication.processEvents()
                qtbot.waitUntil(lambda: len(reload_calls) > 0, timeout=3000)

            # After reload, unmapped_note_types should be empty
            state = _extract_initial_state(reload_calls[-1])
            assert state["unmapped_note_types"] == [], (
                f"Expected empty unmapped_note_types after mapping, "
                f"got {state['unmapped_note_types']}"
            )

            dialog.close()
            QApplication.processEvents()
        finally:
            # Restore original config
            config = anki_mw.addonManager.getConfig(self.ADDON_ID) or {}
            config["mappings"][model_id] = saved_mapping
            anki_mw.addonManager.writeConfig(self.ADDON_ID, config)
