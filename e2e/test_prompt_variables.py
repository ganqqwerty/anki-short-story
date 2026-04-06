"""E2E tests for prompt variables and prompt-card fields across all prompt modes."""

from __future__ import annotations

import json
import uuid
from unittest.mock import patch

from PyQt6.QtWidgets import QApplication

from e2e.fixtures.annotated_story import make_annotated_fixture_json
from e2e.helpers import parse_async_done_payload, wait_for_js_condition

ADDON_NUMERIC_ID = "1000000001"


def _set_config(anki_mw, overrides: dict) -> None:
    """Update addon config with shallow root merge and nested llm merge."""
    cfg = anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or {}
    llm_overrides = overrides.pop("llm", None)
    if llm_overrides is not None:
        cfg["llm"] = {**cfg.get("llm", {}), **llm_overrides}
    cfg.update(overrides)
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, cfg)


def _wait_for_tabs(dialog, n_expected: int = 7, timeout_s: float = 2.0) -> None:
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


def _click_tab_by_label(dialog, label: str) -> None:
    """Click a tab by its visible text."""
    dialog.run_js(
        f"""
        Array.from(document.querySelectorAll('[role="tab"]'))
            .find((button) => button.textContent.trim() === {json.dumps(label)})
            ?.click()
        """
    )
    QApplication.processEvents()


def _open_settings_dialog(anki_mw, qtbot):
    """Open the real SettingsDialog and return it."""
    from anki_short_story.settings import SettingsDialog

    dialog = SettingsDialog(anki_mw)
    qtbot.addWidget(dialog)
    dialog.show()
    QApplication.processEvents()
    return dialog


def _open_story_dialog(anki_mw, collection_with_cards, qtbot):
    """Open StoryWebDialog for the test collection's deck."""
    from anki_short_story.story_dialog import StoryWebDialog

    StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
    dialog = StoryWebDialog.current()
    assert dialog is not None, "StoryWebDialog did not open"
    qtbot.addWidget(dialog)
    return dialog


def _capture_story_eval(dialog) -> list[str]:
    """Capture `webview.eval` calls for async bridge assertions."""
    calls: list[str] = []
    dialog.webview.eval = lambda js: calls.append(js)
    return calls


def _capture_story_html(anki_mw, collection_with_cards):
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


def _extract_initial_state(html: str) -> dict:
    """Extract the serialized initial state from story HTML."""
    marker = "window.__INITIAL_STATE__ = "
    start = html.index(marker) + len(marker)
    end = html.index(";</script>", start)
    json_str = html[start:end].replace("<\\/script>", "</script>")
    return json.loads(json_str)


def _async_cmd(op: str, payload: dict) -> str:
    """Build an async_cmd payload for the story dialog bridge."""
    return "async_cmd:" + json.dumps(
        {"id": str(uuid.uuid4()), "op": op, "payload": payload}
    )


class TestPromptSettingsPreview:
    """Prompt settings preview reflects user-added variables and field selection."""

    def test_preview_updates_after_user_adds_variable_and_reduces_card_fields(
        self, anki_mw, qtbot
    ) -> None:
        dialog = _open_settings_dialog(anki_mw, qtbot)
        _wait_for_tabs(dialog)
        _click_tab_by_label(dialog, "Prompt")

        dialog.run_js(
            """
            Array.from(document.querySelectorAll('button'))
              .find((btn) => btn.textContent?.includes('Add Variable'))
              ?.click()
            """
        )
        QApplication.processEvents()

        wait_for_js_condition(
            dialog,
            "document.querySelectorAll('.chip').length",
            predicate=lambda count: int(count) >= 1,
            timeout=2.0,
        )
        dialog.run_js(
            """
            const chips = document.querySelectorAll('.chip');
            chips[chips.length - 1]?.click();
            """
        )
        QApplication.processEvents()

        dialog.run_js(
            """
            const firstValueInput = document.querySelectorAll('.value-input')[0];
            if (firstValueInput) {
              firstValueInput.value = 'storm on the horizon';
              firstValueInput.dispatchEvent(new Event('input', { bubbles: true }));
              firstValueInput.dispatchEvent(new Event('blur', { bubbles: true }));
            }
            """
        )
        QApplication.processEvents()

        dialog.run_js(
            """
            Array.from(document.querySelectorAll('button'))
              .find((btn) => btn.textContent?.trim() === 'Add Possible Value')
              ?.click()
            """
        )
        QApplication.processEvents()

        wait_for_js_condition(
            dialog,
            "document.querySelectorAll('.value-input').length",
            predicate=lambda count: int(count) == 2,
            timeout=2.0,
        )

        dialog.run_js(
            """
            const secondValueInput = document.querySelectorAll('.value-input')[1];
            if (secondValueInput) {
              secondValueInput.value = 'rain at dusk';
              secondValueInput.dispatchEvent(new Event('input', { bubbles: true }));
              secondValueInput.dispatchEvent(new Event('blur', { bubbles: true }));
            }
            """
        )
        QApplication.processEvents()

        dialog.run_js(
            """
            Array.from(document.querySelectorAll('button'))
              .find((btn) => btn.getAttribute('aria-label') === 'Delete value 1')
              ?.click()
            """
        )
        QApplication.processEvents()

        wait_for_js_condition(
            dialog,
            "document.querySelectorAll('.value-input').length",
            predicate=lambda count: int(count) == 1,
            timeout=2.0,
        )

        remaining_value = wait_for_js_condition(
            dialog,
            "document.querySelector('.value-input')?.value ?? ''",
            predicate=lambda value: str(value) == "rain at dusk",
            timeout=2.0,
        )
        assert remaining_value == "rain at dusk"

        last_delete_disabled = wait_for_js_condition(
            dialog,
            "document.querySelector('button[aria-label=\"Delete value 1\"]')?.disabled ?? false",
            predicate=lambda disabled: bool(disabled) is True,
            timeout=2.0,
        )
        assert last_delete_disabled is True

        dialog.run_js(
            """
            const toggles = document.querySelectorAll('.use-toggle input[type="checkbox"]');
            toggles[toggles.length - 1]?.click();
            """
        )
        QApplication.processEvents()

        dialog.run_js(
            """
            Array.from(document.querySelectorAll('.card-field-option'))
              .find((label) => label.textContent?.includes('sentence'))
              ?.querySelector('input')
              ?.click()
            """
        )
        QApplication.processEvents()

        dialog.run_js(
            """
            Array.from(document.querySelectorAll('button'))
              .find((btn) => btn.textContent?.trim() === 'Preview')
              ?.click()
            """
        )
        QApplication.processEvents()

        prompt_text = wait_for_js_condition(
            dialog,
            "document.querySelector('.prompt-text')?.textContent ?? ''",
            predicate=lambda text: "Additional story directions from selected prompt variables:" in str(text),
            timeout=5.0,
        )
        choices_text = wait_for_js_condition(
            dialog,
            "document.querySelector('.choices')?.textContent ?? ''",
            predicate=lambda text: "New Variable" in str(text),
            timeout=5.0,
        )

        assert "<word>" in prompt_text
        assert "<sentence>" not in prompt_text
        assert "- New Variable: rain at dusk" in prompt_text
        assert "New Variable = rain at dusk" in choices_text

        dialog.close()
        QApplication.processEvents()


class TestPromptModesEndToEnd:
    """Prompt assembly changes are visible in Hobo, Normal, and Advanced mode."""

    def test_hobo_mode_uses_active_variables_and_selected_card_fields(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        _set_config(
            anki_mw,
            {
                "always_show_hobo_mode": True,
                "llm": {
                    "prompt_template": "Keep it about {{ Main_Subject }}.",
                    "prompt_card_fields": ["word"],
                },
                "prompt_variables": [
                    {
                        "name": "Main Subject",
                        "values": ["a missed train"],
                        "use_in_prompt": True,
                    },
                    {
                        "name": "Vibe",
                        "values": ["calm"],
                        "use_in_prompt": False,
                    },
                ],
            },
        )

        html_log, dialog = _capture_story_html(anki_mw, collection_with_cards)
        assert dialog is not None
        qtbot.addWidget(dialog)

        state = _extract_initial_state(html_log[-1])
        prompt = state["hobo_mode"]["prompt"]
        assert state["hobo_mode"]["active"] is True
        assert "Keep it about a missed train." in prompt
        assert "Additional story directions from selected prompt variables:" in prompt
        assert "- Main Subject: a missed train" in prompt
        assert "- Vibe: calm" not in prompt
        assert "<word>Wort0</word>" in prompt
        assert "<sentence>" not in prompt
        assert "<definition>" not in prompt

        dialog.close()
        QApplication.processEvents()

    def test_normal_mode_request_reflects_active_variables_and_selected_fields(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        local_llm_config.set_response("A short story about a missed train.")
        _set_config(
            anki_mw,
            {
                "annotated_mode": False,
                "llm": {
                    "prompt_template": "Keep it about {{ Main_Subject }}.",
                    "prompt_card_fields": ["word"],
                },
                "prompt_variables": [
                    {
                        "name": "Main Subject",
                        "values": ["a missed train"],
                        "use_in_prompt": True,
                    },
                ],
            },
        )

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        dialog.dispatch_bridge_command(
            _async_cmd("generate_story", {"card_ids": collection_with_cards["card_ids"][:3]})
        )

        qtbot.waitUntil(lambda: any("onAsyncDone" in c for c in calls), timeout=10000)
        payload = parse_async_done_payload(calls)
        assert payload is not None and payload["ok"] is True

        request = local_llm_config.last_request_json
        assert request is not None
        assert "response_format" not in request

        prompt = request["messages"][0]["content"]
        assert "Keep it about a missed train." in prompt
        assert "Additional story directions from selected prompt variables:" in prompt
        assert "- Main Subject: a missed train" in prompt
        assert "<word>Wort0</word>" in prompt
        assert "<sentence>" not in prompt
        assert "<definition>" not in prompt

        dialog.close()
        QApplication.processEvents()

    def test_annotated_mode_request_filters_visible_xml_but_keeps_hidden_card_data(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        local_llm_config.set_response(make_annotated_fixture_json())
        _set_config(
            anki_mw,
            {
                "annotated_mode": True,
                "target_language": "German",
                "translation_language": "English",
                "llm": {
                    "prompt_template": "Keep it about {{ Main_Subject }}.",
                    "prompt_card_fields": ["word"],
                },
                "prompt_variables": [
                    {
                        "name": "Main Subject",
                        "values": ["a missed train"],
                        "use_in_prompt": True,
                    },
                ],
            },
        )

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        dialog.dispatch_bridge_command(
            _async_cmd("generate_story", {"card_ids": collection_with_cards["card_ids"][:3]})
        )

        qtbot.waitUntil(lambda: any("onAsyncDone" in c for c in calls), timeout=10000)
        payload = parse_async_done_payload(calls)
        assert payload is not None and payload["ok"] is True

        request = local_llm_config.last_request_json
        assert request is not None
        assert "response_format" in request

        prompt = request["messages"][0]["content"]
        visible_prompt, suffix = prompt.split("\n\nSYSTEM ANNOTATED MODE REQUIREMENTS", 1)

        assert "Keep it about a missed train." in visible_prompt
        assert "Additional story directions from selected prompt variables:" in visible_prompt
        assert "- Main Subject: a missed train" in visible_prompt
        assert "<word>Wort0</word>" in visible_prompt
        assert "<sentence>" not in visible_prompt
        assert "<definition>" not in visible_prompt
        assert '"sentence": "Satz0"' not in suffix
        assert '"definition": "Definition0"' not in suffix

        dialog.close()
        QApplication.processEvents()
