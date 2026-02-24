"""Tests for settings/prompt_tab.py — bridge handler and save logic."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

from anki_short_story.settings.prompt_tab import (
    handle_prompt_bridge_command,
    save_prompt_config,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_DEFAULT_CONFIG = {
    "llm": {
        "prompt_template": "Default template {{ Genre }}",
    },
    "prompt_variables": [
        {"name": "Genre", "values": ["comedy", "drama"]},
    ],
}


def _eval_fn_recorder():
    """Return a mock eval function that records the last call."""
    return MagicMock()


# ---------------------------------------------------------------------------
# save_prompt_config — returns last state received via prompt_save_state
# ---------------------------------------------------------------------------


class TestSavePromptConfig:
    def test_returns_last_state_after_save(self):
        eval_fn = _eval_fn_recorder()
        payload = {
            "template": "New template {{ Mood }}",
            "variables": [{"name": "Mood", "values": ["tense"]}],
        }
        handle_prompt_bridge_command(
            f"prompt_save_state:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        state = save_prompt_config()
        assert state["template"] == "New template {{ Mood }}"
        assert state["variables"] == [{"name": "Mood", "values": ["tense"]}]

    def test_returns_copy_not_reference(self):
        eval_fn = _eval_fn_recorder()
        payload = {"template": "t", "variables": []}
        handle_prompt_bridge_command(
            f"prompt_save_state:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        state1 = save_prompt_config()
        state2 = save_prompt_config()
        assert state1 is not state2


# ---------------------------------------------------------------------------
# handle_prompt_bridge_command — prompt_save_state
# ---------------------------------------------------------------------------


class TestHandlePromptSaveState:
    def test_updates_module_state(self):
        eval_fn = _eval_fn_recorder()
        payload = {"template": "My template", "variables": []}
        handle_prompt_bridge_command(
            f"prompt_save_state:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        state = save_prompt_config()
        assert state["template"] == "My template"

    def test_rejects_variable_named_card(self):
        eval_fn = _eval_fn_recorder()
        payload = {
            "template": "t",
            "variables": [{"name": "card", "values": ["value"]}],
        }
        handle_prompt_bridge_command(
            f"prompt_save_state:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        # eval_fn should be called with an error
        eval_fn.assert_called()
        call_str = eval_fn.call_args[0][0]
        assert "error" in call_str.lower() or "card" in call_str.lower()

    def test_fire_and_forget_no_eval_on_valid_save(self):
        eval_fn = _eval_fn_recorder()
        payload = {"template": "ok", "variables": [{"name": "Genre", "values": ["x"]}]}
        handle_prompt_bridge_command(
            f"prompt_save_state:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        # No eval_fn call for a successful fire-and-forget save
        eval_fn.assert_not_called()


# ---------------------------------------------------------------------------
# handle_prompt_bridge_command — prompt_validate
# ---------------------------------------------------------------------------


class TestHandlePromptValidate:
    def test_valid_template_calls_eval_with_valid_result(self):
        eval_fn = _eval_fn_recorder()
        payload = {
            "template": "{% for card in cards %}{{ card.word }}{% endfor %}",
            "variables": [],
        }
        handle_prompt_bridge_command(
            f"prompt_validate:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        eval_fn.assert_called_once()
        js_call = eval_fn.call_args[0][0]
        assert "onValidationResult" in js_call
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert result["valid"] is True

    def test_invalid_template_calls_eval_with_error(self):
        eval_fn = _eval_fn_recorder()
        payload = {"template": "{% for card in cards %}", "variables": []}  # missing endfor
        handle_prompt_bridge_command(
            f"prompt_validate:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        eval_fn.assert_called_once()
        js_call = eval_fn.call_args[0][0]
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert result["valid"] is False
        assert result["message"] is not None

    def test_unknown_variable_produces_warnings(self):
        eval_fn = _eval_fn_recorder()
        payload = {"template": "{{ Unknown }}", "variables": []}
        handle_prompt_bridge_command(
            f"prompt_validate:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        js_call = eval_fn.call_args[0][0]
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert result["valid"] is True
        assert len(result.get("warnings", [])) > 0

    def test_known_variable_no_warnings(self):
        eval_fn = _eval_fn_recorder()
        payload = {
            "template": "{{ Genre }}",
            "variables": [{"name": "Genre", "values": ["comedy"]}],
        }
        handle_prompt_bridge_command(
            f"prompt_validate:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        js_call = eval_fn.call_args[0][0]
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert result["valid"] is True
        assert result.get("warnings", []) == []


# ---------------------------------------------------------------------------
# handle_prompt_bridge_command — prompt_preview
# ---------------------------------------------------------------------------


class TestHandlePromptPreview:
    def test_renders_prompt_with_variable_choices(self):
        eval_fn = _eval_fn_recorder()
        payload = {
            "template": "{{ Genre }} story",
            "variables": [{"name": "Genre", "values": ["comedy"]}],
        }
        handle_prompt_bridge_command(
            f"prompt_preview:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        eval_fn.assert_called_once()
        js_call = eval_fn.call_args[0][0]
        assert "onPreviewResult" in js_call
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert "comedy" in result["prompt_text"]
        assert "variable_choices" in result

    def test_invalid_template_returns_error(self):
        eval_fn = _eval_fn_recorder()
        payload = {"template": "{% for card in cards %}", "variables": []}
        handle_prompt_bridge_command(
            f"prompt_preview:{json.dumps(payload)}", eval_fn, _DEFAULT_CONFIG
        )
        js_call = eval_fn.call_args[0][0]
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert "error" in result or result.get("prompt_text") is None


# ---------------------------------------------------------------------------
# handle_prompt_bridge_command — prompt_reset_defaults
# ---------------------------------------------------------------------------


class TestHandlePromptResetDefaults:
    def test_calls_eval_with_defaults(self):
        eval_fn = _eval_fn_recorder()
        default_config = {
            "llm": {"prompt_template": "Default {{ Genre }}"},
            "prompt_variables": [{"name": "Genre", "values": ["comedy"]}],
        }
        handle_prompt_bridge_command("prompt_reset_defaults", eval_fn, default_config)
        eval_fn.assert_called_once()
        js_call = eval_fn.call_args[0][0]
        assert "onDefaultsLoaded" in js_call
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert result["template"] == "Default {{ Genre }}"
        assert result["variables"] == [{"name": "Genre", "values": ["comedy"]}]
