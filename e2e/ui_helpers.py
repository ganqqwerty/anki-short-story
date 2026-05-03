"""Shared UI flow helpers for E2E dialog tests."""

from __future__ import annotations

import json
import uuid
from unittest.mock import patch

from PyQt6.QtWidgets import QApplication

from e2e.helpers import wait_for_js_condition


def open_settings_dialog(anki_mw, qtbot):
    """Open the real SettingsDialog and return it."""
    from anki_short_story.settings import SettingsDialog

    dialog = SettingsDialog(anki_mw)
    qtbot.addWidget(dialog)
    dialog.show()
    QApplication.processEvents()
    return dialog


def wait_for_settings_tabs(
    dialog,
    n_expected: int = 7,
    timeout_s: float = 2.0,
) -> None:
    """Wait until the settings tabs are mounted."""
    try:
        wait_for_js_condition(
            dialog,
            "document.querySelectorAll('[role=\"tab\"]').length",
            predicate=lambda n: n >= n_expected,
            timeout=timeout_s,
        )
    except TimeoutError as exc:
        raise TimeoutError(f"Expected {n_expected} tabs, got fewer") from exc


def click_settings_tab(dialog, label: str) -> None:
    """Click a settings tab by its visible text."""
    dialog.run_js(
        f"""
        Array.from(document.querySelectorAll('[role="tab"]'))
            .find((button) => button.textContent.trim() === {json.dumps(label)})
            ?.click()
        """
    )
    QApplication.processEvents()


def click_button_by_text(dialog, text: str) -> None:
    """Click the first button whose trimmed text matches ``text``."""
    dialog.run_js(
        f"""
        Array.from(document.querySelectorAll('button'))
            .find((button) => button.textContent?.trim() === {json.dumps(text)})
            ?.click()
        """
    )
    QApplication.processEvents()


def click_selector(dialog, selector: str) -> None:
    """Click the first element matching ``selector``."""
    dialog.run_js(
        f"document.querySelector({json.dumps(selector)})?.click()"
    )
    QApplication.processEvents()


def query_js(dialog, expr: str, predicate=bool, timeout_s: float = 2.0):
    """Wait for a JavaScript expression and return its result."""
    return wait_for_js_condition(dialog, expr, predicate=predicate, timeout=timeout_s)


def set_text_input_value(dialog, selector: str, value: str) -> None:
    """Set an input or textarea value and dispatch an input event."""
    dialog.run_js(
        f"""
        (() => {{
          const node = document.querySelector({json.dumps(selector)});
          if (!node) return;
          node.value = {json.dumps(value)};
          node.dispatchEvent(new Event('input', {{ bubbles: true }}));
          node.dispatchEvent(new Event('blur', {{ bubbles: true }}));
        }})()
        """
    )
    QApplication.processEvents()


def set_select_value(dialog, selector: str, value: str) -> None:
    """Set a select value and dispatch a change event."""
    dialog.run_js(
        f"""
        (() => {{
          const node = document.querySelector({json.dumps(selector)});
          if (!node) return;
          node.value = {json.dumps(value)};
          node.dispatchEvent(new Event('change', {{ bubbles: true }}));
        }})()
        """
    )
    QApplication.processEvents()


def set_checkbox_value(dialog, selector: str, checked: bool) -> None:
    """Set a checkbox to ``checked`` by clicking only when needed."""
    dialog.run_js(
        f"""
        (() => {{
          const node = document.querySelector({json.dumps(selector)});
          if (!node || node.checked === {json.dumps(checked)}) return;
          node.click();
        }})()
        """
    )
    QApplication.processEvents()


def save_settings_dialog(dialog, qtbot, timeout_ms: int = 3000) -> None:
    """Click OK in settings and wait for the dialog to close."""
    click_button_by_text(dialog, "OK")
    qtbot.waitUntil(lambda: not dialog.isVisible(), timeout=timeout_ms)


def open_story_dialog(anki_mw, collection_with_cards, qtbot):
    """Open StoryWebDialog for the test collection's deck."""
    from anki_short_story.story_dialog import StoryWebDialog

    StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
    dialog = StoryWebDialog.current()
    assert dialog is not None, "StoryWebDialog did not open"
    qtbot.addWidget(dialog)
    return dialog


def capture_story_eval(dialog) -> list[str]:
    """Capture ``webview.eval`` calls for async bridge assertions."""
    calls: list[str] = []
    original = dialog.webview.eval

    def wrapped(js: str):
        calls.append(js)
        return original(js)

    dialog.webview.eval = wrapped
    return calls


def capture_settings_bridge(dialog) -> list[str]:
    """Capture outgoing pycmd bridge commands from the settings webview."""
    calls: list[str] = []
    original = dialog._webview.onBridgeCmd

    def wrapped(cmd: str):
        calls.append(cmd)
        return original(cmd)

    dialog._webview.onBridgeCmd = wrapped
    return calls


def capture_story_html(anki_mw, collection_with_cards):
    """Open story dialog and capture the rendered HTML."""
    from aqt.webview import AnkiWebView

    from anki_short_story.story_dialog import StoryWebDialog

    html_log: list[str] = []
    original_set_html = AnkiWebView.setHtml

    def capturing_set_html(self, html, context=None):
        html_log.append(html)
        if context is None:
            original_set_html(self, html)
        else:
            original_set_html(self, html, context)

    with patch.object(AnkiWebView, "setHtml", capturing_set_html):
        StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])

    return html_log, StoryWebDialog.current()


def extract_initial_state(html: str) -> dict:
    """Extract the serialized initial state from story HTML."""
    marker = "window.__INITIAL_STATE__ = "
    start = html.index(marker) + len(marker)
    end = html.index(";</script>", start)
    json_str = html[start:end].replace("<\\/script>", "</script>")
    return json.loads(json_str)


def async_cmd(op: str, payload: dict) -> str:
    """Build an ``async_cmd`` payload for the story dialog bridge."""
    return "async_cmd:" + json.dumps(
        {"id": str(uuid.uuid4()), "op": op, "payload": payload}
    )


def trigger_story_generation(dialog) -> None:
    """Click the story dialog generate button."""
    click_selector(dialog, "[data-generate-story]")


def async_done_payloads(calls: list[str]) -> list[dict]:
    """Return every parsed ``window.onAsyncDone(...)`` payload from eval calls."""
    payloads: list[dict] = []
    prefix = "window.onAsyncDone("
    for call in calls:
        if call.startswith(prefix) and call.endswith(")"):
            payloads.append(json.loads(call[len(prefix) : -1]))
    return payloads


def last_async_done_payload(calls: list[str]) -> dict | None:
    """Return the most recent ``window.onAsyncDone(...)`` payload, if any."""
    payloads = async_done_payloads(calls)
    return payloads[-1] if payloads else None
