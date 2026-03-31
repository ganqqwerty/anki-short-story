"""E2E tests for SettingsDialog tab navigation and Test API button.

Exercises the real SettingsDialog with its Svelte UI loaded in AnkiWebView:
- all 6 tabs are reachable via click
- the Test API button fires the async_cmd bridge and reaches story_service

Requires Anki runtime. Run with Anki's uv:
    /Applications/Anki.app/Contents/MacOS/uv run pytest e2e/ -v
"""

import json
import time
import uuid
from unittest.mock import patch

import pytest
from PyQt6.QtWidgets import QApplication

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_TAB_LABELS = [
    "AI services",
    "Prompt",
    "Fields for the stories",
    "Text-to-Speech",
    "Story generation params",
    "Tweak buttons",
    "Annotated mode",
]


def _wait_for_tabs(dialog, n_expected: int = 7, timeout_s: float = 5.0) -> None:
    """Poll until n_expected .tab-btn elements appear in the webview DOM.

    AnkiWebView loads content via its internal HTTP server; the Svelte app
    mounts asynchronously after the page request completes.  We poll with a
    short sleep rather than using qtbot.waitUntil because runJavaScript
    callbacks are themselves async and can race with the condition check.
    """
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        result: list = []
        dialog._webview.page().runJavaScript(
            "document.querySelectorAll('.tab-btn').length",
            lambda n, _r=result: _r.append(n),
        )
        # Drain the event queue so the JS callback fires.
        for _ in range(20):
            QApplication.processEvents()
            time.sleep(0.01)
        if result and result[0] >= n_expected:
            return
        time.sleep(0.05)
    pytest.fail(
        f"Svelte app did not mount within {timeout_s:.0f}s "
        f"(expected {n_expected} .tab-btn elements)"
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestSettingsNavigation:
    """Tab switching and Test API in the real SettingsDialog + AnkiWebView."""

    def test_all_tabs_are_reachable(self, anki_mw, qtbot) -> None:
        """Clicking each of the 6 Svelte tabs does not crash."""
        from anki_short_story.settings import SettingsDialog

        dialog = SettingsDialog(anki_mw)
        qtbot.addWidget(dialog)
        dialog.show()
        QApplication.processEvents()

        _wait_for_tabs(dialog)

        # Click each tab by index (0 = AI services … 5 = Tweak buttons)
        for i in range(len(_TAB_LABELS)):
            dialog._webview.eval(
                f"document.querySelectorAll('.tab-btn')[{i}].click()"
            )
            QApplication.processEvents()
            time.sleep(0.05)

        # After clicking the last tab, verify it is active.
        active_text: list = []
        dialog._webview.page().runJavaScript(
            "document.querySelector('.tab-btn.active')?.textContent?.trim() ?? ''",
            lambda t: active_text.append(t),
        )
        qtbot.waitUntil(lambda: bool(active_text), timeout=2000)
        assert active_text[-1] == _TAB_LABELS[-1]

        dialog.close()
        QApplication.processEvents()

    def test_test_api_fires_backend(self, anki_mw, qtbot) -> None:
        """async_cmd 'test_api' reaches story_service and returns ok:true."""
        from anki_short_story.settings import SettingsDialog
        from anki_short_story.settings.commands import handle_settings_command

        dialog = SettingsDialog(anki_mw)
        qtbot.addWidget(dialog)
        dialog.show()
        QApplication.processEvents()

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)

        job_id = str(uuid.uuid4())
        cmd = (
            "async_cmd:"
            + json.dumps(
                {
                    "id": job_id,
                    "op": "test_api",
                    "payload": {
                        "provider": "openai",
                        "api_key": "e2e-test-key",
                        "model": "gpt-4o-mini",
                    },
                }
            )
        )

        with patch(
            "anki_short_story.story_service.test_api_connection"
        ) as mock_test:
            mock_test.return_value = "API connection successful!"

            handle_settings_command(cmd, eval_fn, dialog)

            # Wait for the background thread to call test_api_connection.
            qtbot.waitUntil(lambda: mock_test.called, timeout=5000)

            # Wait for mw.taskman.run_on_main to fire our eval_fn.
            qtbot.waitUntil(
                lambda: any("onAsyncDone" in c for c in eval_calls),
                timeout=5000,
            )

        done_calls = [c for c in eval_calls if "onAsyncDone" in c]
        assert done_calls, "window.onAsyncDone was never called"

        # The payload must report ok:true and include the mocked response.
        done_json = done_calls[-1]
        assert '"ok": true' in done_json or '"ok":true' in done_json, (
            f"Expected ok:true in: {done_json}"
        )
        assert "API connection successful!" in done_json, (
            f"Expected response text in: {done_json}"
        )

        dialog.close()
        QApplication.processEvents()

    def test_fields_tab_search_filters_note_types(self, anki_mw, qtbot) -> None:
        """Search bar on Fields tab filters note type cards in the DOM."""
        from anki_short_story.settings import SettingsDialog

        dialog = SettingsDialog(anki_mw)
        qtbot.addWidget(dialog)
        dialog.show()
        QApplication.processEvents()

        _wait_for_tabs(dialog)

        # Navigate to "Fields for the stories" tab (index 2)
        dialog._webview.eval(
            "document.querySelectorAll('.tab-btn')[2].click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        # Count initial note-type-group elements
        total_count: list = []
        dialog._webview.page().runJavaScript(
            "document.querySelectorAll('.note-type-group').length",
            lambda n: total_count.append(n),
        )
        qtbot.waitUntil(lambda: bool(total_count), timeout=3000)
        initial = total_count[-1]

        # Type an unlikely search term to filter everything out
        dialog._webview.eval(
            "(() => {"
            "  const input = document.querySelector('.search-input');"
            "  input.value = 'ZZZZUNLIKELYNOTYPENAME';"
            "  input.dispatchEvent(new Event('input', {bubbles: true}));"
            "})()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        filtered_count: list = []
        dialog._webview.page().runJavaScript(
            "document.querySelectorAll('.note-type-group').length",
            lambda n: filtered_count.append(n),
        )
        qtbot.waitUntil(lambda: bool(filtered_count), timeout=3000)
        assert filtered_count[-1] == 0, (
            f"Expected 0 note types after filtering, got {filtered_count[-1]}"
        )

        # Clear search — all note types should reappear
        dialog._webview.eval(
            "(() => {"
            "  const input = document.querySelector('.search-input');"
            "  input.value = '';"
            "  input.dispatchEvent(new Event('input', {bubbles: true}));"
            "})()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        restored_count: list = []
        dialog._webview.page().runJavaScript(
            "document.querySelectorAll('.note-type-group').length",
            lambda n: restored_count.append(n),
        )
        qtbot.waitUntil(lambda: bool(restored_count), timeout=3000)
        assert restored_count[-1] == initial, (
            f"Expected {initial} note types after clearing search, got {restored_count[-1]}"
        )

        dialog.close()
        QApplication.processEvents()
