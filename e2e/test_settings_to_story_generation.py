"""E2E tests for real settings-to-story generation round trips."""

from __future__ import annotations

import json

from PyQt6.QtWidgets import QApplication

from e2e.fixtures.annotated_story import make_annotated_fixture_json
from e2e.ui_helpers import (
    async_done_payloads,
    capture_story_eval,
    click_button_by_text,
    click_settings_tab,
    open_settings_dialog,
    open_story_dialog,
    query_js,
    save_settings_dialog,
    set_checkbox_value,
    set_select_value,
    set_text_input_value,
    trigger_story_generation,
    wait_for_settings_tabs,
)

ADDON_NUMERIC_ID = "1000000001"


def _get_config(anki_mw) -> dict:
    return anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or {}


def _set_config(anki_mw, overrides: dict) -> None:
    """Update add-on config with shallow root merge and nested llm merge."""
    config = _get_config(anki_mw)
    llm_overrides = overrides.pop("llm", None)
    if llm_overrides is not None:
        config["llm"] = {**config.get("llm", {}), **llm_overrides}
    config.update(overrides)
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, config)


def _wait_for_async_done_count(qtbot, calls: list[str], count: int) -> dict:
    qtbot.waitUntil(
        lambda: len(async_done_payloads(calls)) >= count,
        timeout=10000,
    )
    return async_done_payloads(calls)[count - 1]


def _set_prompt_card_fields(dialog, included: set[str]) -> None:
    dialog.run_js(
        f"""
        (() => {{
          const included = new Set({sorted(included)!r});
          Array.from(document.querySelectorAll('.card-field-option')).forEach((label) => {{
            const input = label.querySelector('input[type="checkbox"]');
            const text = label.textContent?.trim() ?? '';
            if (!input) return;
            const shouldBeChecked = included.has(text);
            if (input.checked !== shouldBeChecked) {{
              input.click();
            }}
          }});
        }})()
        """
    )
    QApplication.processEvents()


def _set_checkbox_row(dialog, text: str, checked: bool) -> None:
    dialog.run_js(
        f"""
        (() => {{
          const row = Array.from(document.querySelectorAll('label.checkbox-row'))
            .find((label) => label.textContent?.includes({text!r}));
          const input = row?.querySelector('input[type="checkbox"]');
          if (!input || input.checked === {json.dumps(checked)}) return;
          input.click();
        }})()
        """
    )
    QApplication.processEvents()


def _add_active_prompt_variable(dialog, value: str) -> None:
    dialog.run_js(
        """
        Array.from(document.querySelectorAll('button'))
          .find((button) => button.textContent?.includes('Add Variable'))
          ?.click()
        """
    )
    QApplication.processEvents()
    query_js(
        dialog,
        "document.querySelectorAll('.chip').length",
        predicate=lambda count: int(count) >= 1,
    )
    dialog.run_js(
        """
        const chips = document.querySelectorAll('.chip');
        chips[chips.length - 1]?.click();
        """
    )
    QApplication.processEvents()
    query_js(
        dialog,
        "document.querySelectorAll('.value-input').length",
        predicate=lambda count: int(count) >= 1,
    )
    set_text_input_value(dialog, ".value-input", value)
    set_checkbox_value(dialog, ".chip:last-of-type .use-toggle input[type='checkbox']", True)


def _request_prompt(local_llm_config) -> str:
    request = local_llm_config.last_request_json
    assert request is not None
    return request["messages"][0]["content"]


class TestSettingsToStoryGeneration:
    def test_prompt_settings_round_trip_normal_generation(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        local_llm_config.set_response("A short story about a missed train.")

        settings = open_settings_dialog(anki_mw, qtbot)
        wait_for_settings_tabs(settings)
        click_settings_tab(settings, "Prompt")
        set_text_input_value(
            settings,
            "#template-textarea",
            "Keep it about {{ New_Variable }}.",
        )
        _set_prompt_card_fields(settings, {"word"})
        _add_active_prompt_variable(settings, "a missed train")
        save_settings_dialog(settings, qtbot)

        config = _get_config(anki_mw)
        assert config["llm"]["prompt_template"] == "Keep it about {{ New_Variable }}."
        assert config["llm"]["prompt_card_fields"] == ["word"]
        assert config["prompt_variables"][0]["values"] == ["a missed train"]
        assert config["prompt_variables"][0]["use_in_prompt"] is True

        story = open_story_dialog(anki_mw, collection_with_cards, qtbot)
        query_js(story, "document.querySelector('[data-generate-story]') !== null")
        calls = capture_story_eval(story)
        trigger_story_generation(story)

        payload = _wait_for_async_done_count(qtbot, calls, 1)
        assert payload["ok"] is True

        request = local_llm_config.last_request_json
        assert request is not None
        assert "response_format" not in request

        prompt = _request_prompt(local_llm_config)
        assert "Keep it about a missed train." in prompt
        assert "Additional story directions from selected prompt variables:" in prompt
        assert "- New Variable: a missed train" in prompt
        assert "<word>Wort0</word>" in prompt
        assert "<sentence>" not in prompt
        assert "<definition>" not in prompt

        story.close()
        QApplication.processEvents()

    def test_prompt_settings_round_trip_annotated_generation(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        local_llm_config.set_response(make_annotated_fixture_json())

        settings = open_settings_dialog(anki_mw, qtbot)
        wait_for_settings_tabs(settings)
        click_settings_tab(settings, "Prompt")
        set_text_input_value(
            settings,
            "#template-textarea",
            "Write in {{ target_language }} about {{ New_Variable }}.",
        )
        set_text_input_value(settings, "#prompt-target-language", "Italian")
        set_text_input_value(settings, "#prompt-translation-language", "English")
        _set_prompt_card_fields(settings, {"word"})
        _add_active_prompt_variable(settings, "a missed train")
        click_settings_tab(settings, "Annotated mode")
        set_checkbox_value(settings, "[data-annotated-toggle]", True)
        save_settings_dialog(settings, qtbot)

        config = _get_config(anki_mw)
        assert config["annotated_mode"] is True
        assert config["target_language"] == "Italian"
        assert config["translation_language"] == "English"

        story = open_story_dialog(anki_mw, collection_with_cards, qtbot)
        query_js(story, "document.querySelector('[data-generate-story]') !== null")
        calls = capture_story_eval(story)
        trigger_story_generation(story)

        payload = _wait_for_async_done_count(qtbot, calls, 1)
        assert payload["ok"] is True

        request = local_llm_config.last_request_json
        assert request is not None
        assert "response_format" in request

        prompt = _request_prompt(local_llm_config)
        visible_prompt, _suffix = prompt.split(
            "\n\nSYSTEM ANNOTATED MODE REQUIREMENTS",
            1,
        )
        assert "Write in Italian about a missed train." in visible_prompt
        assert "Additional story directions from selected prompt variables:" in visible_prompt
        assert "- New Variable: a missed train" in visible_prompt
        assert "<word>Wort0</word>" in visible_prompt
        assert "<sentence>" not in visible_prompt
        assert "<definition>" not in visible_prompt

        token_count = query_js(
            story,
            "document.querySelectorAll('[data-pos]').length",
            predicate=lambda count: int(count) > 0,
            timeout_s=10.0,
        )
        assert int(token_count) > 0

        story.close()
        QApplication.processEvents()

    def test_provider_gating_round_trip_enables_annotated_generation(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        local_llm_config.set_response(make_annotated_fixture_json())
        _set_config(
            anki_mw,
            {
                "llm": {
                    "provider": "anthropic",
                    "model": "claude-3-5-sonnet",
                }
            },
        )

        settings = open_settings_dialog(anki_mw, qtbot)
        wait_for_settings_tabs(settings)
        click_settings_tab(settings, "Annotated mode")
        annotated_disabled = query_js(
            settings,
            "document.querySelector('[data-annotated-toggle]')?.disabled === true",
        )
        assert annotated_disabled is True

        click_settings_tab(settings, "AI services")
        set_select_value(settings, "select", "local")
        assert query_js(settings, "document.querySelector('#api-key-input').value === ''")
        set_text_input_value(settings, "#api-key-input", "local-test")
        click_settings_tab(settings, "Annotated mode")
        annotated_enabled = query_js(
            settings,
            "document.querySelector('[data-annotated-toggle]')?.disabled === false",
        )
        assert annotated_enabled is True
        set_checkbox_value(settings, "[data-annotated-toggle]", True)
        save_settings_dialog(settings, qtbot)

        config = _get_config(anki_mw)
        assert config["annotated_mode"] is True
        assert config["llm"]["provider"] == "local"
        assert config["llm"]["model"] == "local"

        story = open_story_dialog(anki_mw, collection_with_cards, qtbot)
        query_js(story, "document.querySelector('[data-generate-story]') !== null")
        calls = capture_story_eval(story)
        trigger_story_generation(story)

        payload = _wait_for_async_done_count(qtbot, calls, 1)
        assert payload["ok"] is True

        request = local_llm_config.last_request_json
        assert request is not None
        assert "response_format" in request
        assert request["model"] == "local"

        story.close()
        QApplication.processEvents()

    def test_params_round_trip_updates_story_initial_state_and_request(
        self, anki_mw, collection_with_linkable_cards, local_llm_config, qtbot
    ) -> None:
        local_llm_config.set_response("A story using the saved card-selection settings.")

        settings = open_settings_dialog(anki_mw, qtbot)
        wait_for_settings_tabs(settings)
        click_settings_tab(settings, "Story generation params")
        set_select_value(settings, "#limit-select", "5")
        set_select_value(settings, "#view-mode-select", "detailed")
        _set_checkbox_row(settings, "Send words in random order", True)
        save_settings_dialog(settings, qtbot)

        config = _get_config(anki_mw)
        assert config["card_selection"]["limit"] == 5
        assert config["card_selection"]["randomize_order"] is True
        assert config["card_view_mode"] == "detailed"

        story = open_story_dialog(anki_mw, collection_with_linkable_cards, qtbot)
        row_count = query_js(
            story,
            "document.querySelectorAll('[data-testid=\"card-table\"] tbody tr').length",
            predicate=lambda count: int(count) == 5,
            timeout_s=5.0,
        )
        assert int(row_count) == 5
        randomize_enabled = query_js(
            story,
            "window.__INITIAL_STATE__.config.card_selection.randomize_order === true",
        )
        assert randomize_enabled is True

        calls = capture_story_eval(story)
        trigger_story_generation(story)

        payload = _wait_for_async_done_count(qtbot, calls, 1)
        assert payload["ok"] is True

        prompt = _request_prompt(local_llm_config)
        assert prompt.count("<card_id>") == 5

        story.close()
        QApplication.processEvents()

    def test_hobo_mode_setting_round_trip_opens_story_in_hobo_mode(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        settings = open_settings_dialog(anki_mw, qtbot)
        wait_for_settings_tabs(settings)
        click_settings_tab(settings, "Story generation params")
        _set_checkbox_row(settings, "Always show Hobo Mode", True)
        save_settings_dialog(settings, qtbot)

        config = _get_config(anki_mw)
        assert config["always_show_hobo_mode"] is True

        story = open_story_dialog(anki_mw, collection_with_cards, qtbot)
        hobo_active = query_js(
            story,
            "window.__INITIAL_STATE__.hobo_mode.active === true",
        )
        assert hobo_active is True
        hobo_heading = query_js(
            story,
            "document.body.textContent.includes('Hobo Mode')",
            timeout_s=5.0,
        )
        assert hobo_heading is True

        story.close()
        QApplication.processEvents()

    def test_tweak_settings_round_trip_updates_tweak_request_and_ui(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        settings = open_settings_dialog(anki_mw, qtbot)
        wait_for_settings_tabs(settings)
        click_settings_tab(settings, "Tweak buttons")
        set_text_input_value(settings, "#label-0", "Darker")
        set_text_input_value(settings, "#prompt-0", "Make it darker.")
        save_settings_dialog(settings, qtbot)

        config = _get_config(anki_mw)
        assert config["tweaks"][0]["label"] == "Darker"
        assert config["tweaks"][0]["prompt"] == "Make it darker."

        local_llm_config.set_response("Original story about Wort0.")
        story = open_story_dialog(anki_mw, collection_with_cards, qtbot)
        query_js(story, "document.querySelector('[data-generate-story]') !== null")
        calls = capture_story_eval(story)
        trigger_story_generation(story)

        generate_payload = _wait_for_async_done_count(qtbot, calls, 1)
        assert generate_payload["ok"] is True
        generated_story_visible = query_js(
            story,
            "document.body.textContent.includes('Original story about Wort0.')",
            timeout_s=10.0,
        )
        assert generated_story_visible is True

        local_llm_config.set_response("A darker story about Wort0.")
        click_button_by_text(story, "Darker")

        tweak_payload = _wait_for_async_done_count(qtbot, calls, 2)
        assert tweak_payload["ok"] is True

        request = local_llm_config.last_request_json
        assert request is not None
        assert request["messages"][-1]["content"] == "Make it darker."
        tweaked_story_visible = query_js(
            story,
            "document.body.textContent.includes('A darker story about Wort0.')",
            timeout_s=10.0,
        )
        assert tweaked_story_visible is True

        story.close()
        QApplication.processEvents()

    def test_field_mapping_round_trip_restores_generation_for_unmapped_note_type(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        model_id = collection_with_cards["model_id"]
        config = _get_config(anki_mw)
        config["mappings"].pop(model_id, None)
        anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, config)

        settings = open_settings_dialog(anki_mw, qtbot)
        wait_for_settings_tabs(settings)
        click_settings_tab(settings, "Fields for the stories")
        set_select_value(settings, f"#tw-{model_id}", "Word")
        set_select_value(settings, f"#def-{model_id}", "Definition")
        set_select_value(settings, f"#sent-{model_id}", "Sentence")
        save_settings_dialog(settings, qtbot)

        saved_config = _get_config(anki_mw)
        assert saved_config["mappings"][model_id] == {
            "target_word": "Word",
            "definition": "Definition",
            "target_sentence": "Sentence",
        }

        local_llm_config.set_response("Mapped cards can generate again.")
        story = open_story_dialog(anki_mw, collection_with_cards, qtbot)
        unmapped_cleared = query_js(
            story,
            "window.__INITIAL_STATE__.unmapped_note_types.length === 0",
        )
        assert unmapped_cleared is True

        calls = capture_story_eval(story)
        trigger_story_generation(story)

        payload = _wait_for_async_done_count(qtbot, calls, 1)
        assert payload["ok"] is True

        prompt = _request_prompt(local_llm_config)
        assert "<word>Wort0</word>" in prompt
        assert "<sentence>Satz0</sentence>" in prompt

        story.close()
        QApplication.processEvents()
