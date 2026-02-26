"""E2E tests for SettingsDialog — exercises real QDialog and AnkiWebView.

Requires Anki runtime. Run with Anki's uv:
    /Applications/Anki.app/Contents/MacOS/uv run pytest e2e/ -v
"""

import json

from PyQt6.QtWidgets import QApplication


class TestSettingsDialogLifecycle:
    def test_settings_dialog_creates_and_shows(self, anki_mw, qtbot) -> None:
        """SettingsDialog is a real QDialog and becomes visible."""
        from anki_short_story.settings import SettingsDialog

        dialog = SettingsDialog(anki_mw)
        qtbot.addWidget(dialog)
        dialog.show()
        QApplication.processEvents()

        assert dialog.isVisible()
        dialog.close()
        QApplication.processEvents()

    def test_initial_state_injected_into_webview(self, anki_mw, qtbot) -> None:
        """The HTML generated for the settings webview contains __INITIAL_STATE__.

        Tests at the Python HTML-generation level rather than reading back the
        webview DOM — AnkiWebView loads content via its internal HTTP server,
        so DOM readback requires a full async page load which is brittle.
        """
        from anki_short_story.settings import _render_settings_html

        config = anki_mw.addonManager.getConfig("1000000001") or {}
        html = _render_settings_html(config)

        assert "window.__INITIAL_STATE__" in html

    def test_initial_state_has_required_keys(self, anki_mw, qtbot) -> None:
        """build_initial_state returns JSON with config, note_types, providers, etc."""
        from anki_short_story.settings.initial_state import build_initial_state

        config = anki_mw.addonManager.getConfig("1000000001") or {}
        state_json = build_initial_state(config)
        state = json.loads(state_json)

        assert "config" in state
        assert "note_types" in state
        assert "providers" in state
        assert "tts_providers" in state

    def test_save_command_writes_config(self, anki_mw, qtbot) -> None:
        """settings_save pycmd calls addonManager.writeConfig without crashing."""
        from unittest.mock import patch

        from anki_short_story.settings import SettingsDialog
        from anki_short_story.settings.commands import handle_settings_command

        dialog = SettingsDialog(anki_mw)
        qtbot.addWidget(dialog)

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)

        # Payload is the full config dict directly (not wrapped in {"config": ...}).
        # _handle_settings_save parses the payload with json.loads and writes it.
        config_data = anki_mw.addonManager.getConfig("1000000001") or {}

        with patch.object(
            anki_mw.addonManager, "writeConfig", wraps=anki_mw.addonManager.writeConfig
        ) as mock_write:
            handle_settings_command(
                f"settings_save:{json.dumps(config_data)}",
                eval_fn,
                dialog,
            )
            QApplication.processEvents()

            assert mock_write.called
