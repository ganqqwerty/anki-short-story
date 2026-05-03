"""E2E tests for prompt variables and prompt-card fields across all prompt modes."""

from __future__ import annotations

import json

from PyQt6.QtWidgets import QApplication

from e2e.fixtures.annotated_story import make_annotated_fixture_json
from e2e.helpers import parse_async_done_payload, wait_for_js_condition
from e2e.ui_helpers import (
    async_cmd,
    capture_settings_bridge,
    capture_story_eval,
    capture_story_html,
    click_settings_tab,
    extract_initial_state,
    open_settings_dialog,
    open_story_dialog,
    wait_for_settings_tabs,
)

ADDON_NUMERIC_ID = "1000000001"


def _set_config(anki_mw, overrides: dict) -> None:
    """Update addon config with shallow root merge and nested llm merge."""
    cfg = anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or {}
    llm_overrides = overrides.pop("llm", None)
    if llm_overrides is not None:
        cfg["llm"] = {**cfg.get("llm", {}), **llm_overrides}
    cfg.update(overrides)
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, cfg)


class TestPromptSettingsPreview:
    """Prompt settings preview reflects user-added variables and field selection."""

    def test_preview_updates_after_user_adds_variable_payload(
        self, anki_mw, qtbot
    ) -> None:
        dialog = open_settings_dialog(anki_mw, qtbot)
        bridge_calls = capture_settings_bridge(dialog)
        wait_for_settings_tabs(dialog)
        click_settings_tab(dialog, "Prompt")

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
            Array.from(document.querySelectorAll('button'))
              .find((btn) => btn.textContent?.trim() === 'Preview')
              ?.click()
            """
        )
        QApplication.processEvents()

        qtbot.waitUntil(
            lambda: any(cmd.startswith("prompt_preview:") for cmd in bridge_calls),
            timeout=5000,
        )
        payload = json.loads(
            next(cmd for cmd in reversed(bridge_calls) if cmd.startswith("prompt_preview:"))[
                len("prompt_preview:"):
            ]
        )

        assert payload["variables"][-1] == {
            "name": "New Variable",
            "values": ["rain at dusk"],
            "use_in_prompt": True,
        }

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

        html_log, dialog = capture_story_html(anki_mw, collection_with_cards)
        assert dialog is not None
        qtbot.addWidget(dialog)

        state = extract_initial_state(html_log[-1])
        prompt = state["hobo_mode"]["prompt"]
        assert state["hobo_mode"]["active"] is True
        assert "Keep it about a missed train." in prompt
        assert "Additional story directions from selected prompt variables:" in prompt
        assert "- Main Subject: a missed train" in prompt
        assert "- Vibe: calm" not in prompt
        assert "<card_id>" in prompt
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

        dialog = open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = capture_story_eval(dialog)

        dialog.dispatch_bridge_command(
            async_cmd("generate_story", {"card_ids": collection_with_cards["card_ids"][:3]})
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
        assert "<card_id>" in prompt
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

        dialog = open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = capture_story_eval(dialog)

        dialog.dispatch_bridge_command(
            async_cmd("generate_story", {"card_ids": collection_with_cards["card_ids"][:3]})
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
        assert "<card_id>" in visible_prompt
        assert "<word>Wort0</word>" in visible_prompt
        assert "<sentence>" not in visible_prompt
        assert "<definition>" not in visible_prompt
        assert '"sentence": "Satz0"' not in suffix
        assert '"definition": "Definition0"' not in suffix

        dialog.close()
        QApplication.processEvents()
