"""E2E tests for SettingsDialog tab navigation and Test API button.

Exercises the real SettingsDialog with its Svelte UI loaded in AnkiWebView:
- all 6 tabs are reachable via click
- the Test API button fires the async_cmd bridge and reaches story_service

Requires Anki runtime. Run with Anki's uv:
    /Applications/Anki.app/Contents/MacOS/uv run pytest e2e/ -v
"""

import json
import uuid
from unittest.mock import patch

import pytest
from PyQt6.QtWidgets import QApplication

from e2e.helpers import parse_async_done_payload, wait_for_js_condition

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


def _wait_for_tabs(dialog, n_expected: int = 7, timeout_s: float = 2.0) -> None:
    """Wait until the expected tab buttons are mounted."""
    try:
        wait_for_js_condition(
            dialog,
            "document.querySelectorAll('[role=\"tab\"]').length",
            predicate=lambda n: n >= n_expected,
            timeout=timeout_s,
        )
    except TimeoutError as exc:
        pytest.fail(
            f"Svelte app did not mount within {timeout_s:.0f}s "
            f"(expected {n_expected} tabs; {exc})"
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
            dialog.run_js(
                f"document.querySelectorAll('[role=\"tab\"]')[{i}].click()"
            )
            QApplication.processEvents()

        # After clicking the last tab, verify it is active.
        expected = _TAB_LABELS[-1]
        active_text = wait_for_js_condition(
            dialog,
            "document.querySelector('[role=\"tab\"][aria-selected=\"true\"]')?.textContent?.trim() ?? ''",
            predicate=lambda s, target=expected: s == target,
            timeout=2.0,
        )
        assert active_text == expected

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

        done_payload = parse_async_done_payload(eval_calls)
        assert done_payload is not None, "window.onAsyncDone was never called"
        assert done_payload["ok"] is True
        assert done_payload["result"]["response"] == "API connection successful!"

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
        dialog.run_js(
            "document.querySelectorAll('[role=\"tab\"]')[2].click()"
        )
        QApplication.processEvents()

        initial = wait_for_js_condition(
            dialog,
            "document.querySelectorAll('.note-type-group').length",
            predicate=lambda n: n > 0,
            timeout=3.0,
        )

        # Type an unlikely search term to filter everything out
        dialog.run_js(
            "(() => {"
            "  const input = document.querySelector('input[aria-label=\"Search note types\"]');"
            "  input.value = 'ZZZZUNLIKELYNOTYPENAME';"
            "  input.dispatchEvent(new Event('input', {bubbles: true}));"
            "})()"
        )
        QApplication.processEvents()

        filtered_count = wait_for_js_condition(
            dialog,
            "document.querySelectorAll('.note-type-group').length",
            predicate=lambda n: n == 0,
            timeout=3.0,
        )
        assert filtered_count == 0, f"Expected 0 note types after filtering, got {filtered_count}"

        # Clear search — all note types should reappear
        dialog.run_js(
            "(() => {"
            "  const input = document.querySelector('input[aria-label=\"Search note types\"]');"
            "  input.value = '';"
            "  input.dispatchEvent(new Event('input', {bubbles: true}));"
            "})()"
        )
        QApplication.processEvents()

        restored_count = wait_for_js_condition(
            dialog,
            "document.querySelectorAll('.note-type-group').length",
            predicate=lambda n, init=initial: n == init,
            timeout=3.0,
        )
        assert restored_count == initial, (
            f"Expected {initial} note types after clearing search, got {restored_count}"
        )

        dialog.close()
        QApplication.processEvents()


def test_story_model_choices(anki_mw, qtbot) -> None:
    """Check suggestions from Python in the real settings webview."""
    from anki_short_story.settings import SettingsDialog

    dialog = SettingsDialog(anki_mw)
    qtbot.addWidget(dialog)
    dialog.show()
    _wait_for_tabs(dialog)
    dialog.run_js("""
        const provider = document.querySelector('#provider-select');
        provider.value = 'gemini';
        provider.dispatchEvent(new Event('change', {bubbles: true}));
    """)
    wait_for_js_condition(
        dialog,
        "Array.from(document.querySelectorAll('.models button'), b => b.textContent.trim())",
        predicate=lambda ids: ids == ["gemini-3.5-flash-lite", "gemini-3.8-flash"],
    )
    dialog.run_js("document.querySelectorAll('.models button')[1].click()")
    wait_for_js_condition(dialog, "document.querySelector('#model-input').value === 'gemini-3.8-flash'")
    dialog.close()
