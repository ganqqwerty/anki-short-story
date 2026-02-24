"""Tests for prompt bridge handlers in settings/bridge.py (Phase 1).

These tests cover the prompt_* bridge commands that were migrated from
settings/prompt_tab.py into settings/bridge.py. The pull-model save
(save_prompt_config) has been removed; the real save goes via settings_save.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock

from anki_short_story.settings.bridge import handle_settings_bridge_command


def _eval():
    return MagicMock()


def _call(cmd: str, eval_fn=None):
    """Call handle_settings_bridge_command with a mock dialog."""
    if eval_fn is None:
        eval_fn = _eval()
    handle_settings_bridge_command(cmd, eval_fn, MagicMock())
    return eval_fn


# ---------------------------------------------------------------------------
# prompt_save_state
# ---------------------------------------------------------------------------


class TestHandlePromptSaveState:
    def test_rejects_variable_named_card(self):
        eval_fn = _eval()
        payload = {
            "template": "t",
            "variables": [{"name": "card", "values": ["value"]}],
        }
        _call(f"prompt_save_state:{json.dumps(payload)}", eval_fn)
        eval_fn.assert_called()
        call_str = eval_fn.call_args[0][0]
        assert "error" in call_str.lower() or "card" in call_str.lower()

    def test_fire_and_forget_no_eval_on_valid_save(self):
        eval_fn = _eval()
        payload = {"template": "ok", "variables": [{"name": "Genre", "values": ["x"]}]}
        _call(f"prompt_save_state:{json.dumps(payload)}", eval_fn)
        eval_fn.assert_not_called()


# ---------------------------------------------------------------------------
# prompt_validate
# ---------------------------------------------------------------------------


class TestHandlePromptValidate:
    def test_valid_template_calls_eval_with_valid_result(self):
        eval_fn = _eval()
        payload = {
            "template": "{% for card in cards %}{{ card.word }}{% endfor %}",
            "variables": [],
        }
        _call(f"prompt_validate:{json.dumps(payload)}", eval_fn)
        eval_fn.assert_called_once()
        js_call = eval_fn.call_args[0][0]
        assert "onValidationResult" in js_call
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert result["valid"] is True

    def test_invalid_template_calls_eval_with_error(self):
        eval_fn = _eval()
        payload = {"template": "{% for card in cards %}", "variables": []}
        _call(f"prompt_validate:{json.dumps(payload)}", eval_fn)
        eval_fn.assert_called_once()
        js_call = eval_fn.call_args[0][0]
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert result["valid"] is False
        assert result["message"] is not None

    def test_unknown_variable_produces_warnings(self):
        eval_fn = _eval()
        payload = {"template": "{{ Unknown }}", "variables": []}
        _call(f"prompt_validate:{json.dumps(payload)}", eval_fn)
        js_call = eval_fn.call_args[0][0]
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert result["valid"] is True
        assert len(result.get("warnings", [])) > 0

    def test_known_variable_no_warnings(self):
        eval_fn = _eval()
        payload = {
            "template": "{{ Genre }}",
            "variables": [{"name": "Genre", "values": ["comedy"]}],
        }
        _call(f"prompt_validate:{json.dumps(payload)}", eval_fn)
        js_call = eval_fn.call_args[0][0]
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert result["valid"] is True
        assert result.get("warnings", []) == []


# ---------------------------------------------------------------------------
# prompt_preview
# ---------------------------------------------------------------------------


class TestHandlePromptPreview:
    def test_renders_prompt_with_variable_choices(self):
        eval_fn = _eval()
        payload = {
            "template": "{{ Genre }} story",
            "variables": [{"name": "Genre", "values": ["comedy"]}],
        }
        _call(f"prompt_preview:{json.dumps(payload)}", eval_fn)
        eval_fn.assert_called_once()
        js_call = eval_fn.call_args[0][0]
        assert "onPreviewResult" in js_call
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert "comedy" in result["prompt_text"]
        assert "variable_choices" in result

    def test_invalid_template_returns_error(self):
        eval_fn = _eval()
        payload = {"template": "{% for card in cards %}", "variables": []}
        _call(f"prompt_preview:{json.dumps(payload)}", eval_fn)
        js_call = eval_fn.call_args[0][0]
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert "error" in result or result.get("prompt_text") is None


# ---------------------------------------------------------------------------
# prompt_reset_defaults
# ---------------------------------------------------------------------------


class TestHandlePromptResetDefaults:
    def test_calls_eval_with_defaults(self, monkeypatch):
        eval_fn = _eval()
        default_config = {
            "llm": {"prompt_template": "Default {{ Genre }}"},
            "prompt_variables": [{"name": "Genre", "values": ["comedy"]}],
        }
        mock_mw = MagicMock()
        mock_mw.addonManager.addonFromModule.return_value = "test_addon"
        mock_mw.addonManager.addonConfigDefaults.return_value = default_config
        monkeypatch.setattr("aqt.mw", mock_mw)

        _call("prompt_reset_defaults", eval_fn)

        eval_fn.assert_called_once()
        js_call = eval_fn.call_args[0][0]
        assert "onDefaultsLoaded" in js_call
        result = json.loads(js_call.split("(", 1)[1].rstrip(")"))
        assert result["template"] == "Default {{ Genre }}"
        assert result["variables"] == [{"name": "Genre", "values": ["comedy"]}]
