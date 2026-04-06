"""Tests for settings/commands.py — the settings pycmd dispatcher.

Tests run outside Anki via mocks in conftest.py.
"""

import json
import sys
from unittest.mock import MagicMock, patch

from anki_short_story.settings.commands import handle_settings_command


class _ImmediateThread:
    """Drop-in for threading.Thread that runs the target synchronously in start()."""

    def __init__(self, target, daemon=True):
        self._target = target

    def start(self):
        self._target()


def _make_dialog():
    """Return a fake QDialog with accept/reject tracking."""
    dialog = MagicMock()
    dialog.accepted = False
    dialog.rejected = False
    dialog.accept.side_effect = lambda: setattr(dialog, "accepted", True)
    dialog.reject.side_effect = lambda: setattr(dialog, "rejected", True)
    return dialog


def _capture_eval():
    calls: list[str] = []

    def eval_fn(js: str) -> None:
        calls.append(js)

    return calls, eval_fn


def _extract_callback_payload(js: str, callback_name: str) -> dict:
    prefix = f"window.{callback_name}("
    assert js.startswith(prefix), f"Expected callback {callback_name}, got: {js}"
    return json.loads(js[len(prefix):-1])


def _find_callback_payload(calls: list[str], callback_name: str) -> dict:
    for js in calls:
        if js.startswith(f"window.{callback_name}("):
            return _extract_callback_payload(js, callback_name)
    raise AssertionError(f"{callback_name} was never called. Calls: {calls}")


# ---------------------------------------------------------------------------
# Lifecycle handlers
# ---------------------------------------------------------------------------

class TestHandleSettingsSave:

    def test_writes_config_and_accepts_dialog(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        config = {"llm": {"api_key": "sk-test"}, "debug_logging": False}

        mw = sys.modules["aqt"].mw
        mw.addonManager.writeConfig.reset_mock()

        result = handle_settings_command(
            f"settings_save:{json.dumps(config)}", eval_fn, dialog
        )

        assert result is True
        mw.addonManager.writeConfig.assert_called_once()
        assert dialog.accepted is True

    def test_invalid_json_fires_error(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()

        result = handle_settings_command("settings_save:not valid json", eval_fn, dialog)

        assert result is True
        assert dialog.accepted is False
        assert any("onSaveError" in c for c in calls)


class TestHandleSettingsCancel:

    def test_cancel_rejects_dialog(self):
        dialog = _make_dialog()
        _, eval_fn = _capture_eval()

        result = handle_settings_command("settings_cancel", eval_fn, dialog)

        assert result is True
        assert dialog.rejected is True


class TestHandleUnknownCommand:

    def test_unknown_command_returns_false(self):
        dialog = _make_dialog()
        _, eval_fn = _capture_eval()

        result = handle_settings_command("not_a_real_command:data", eval_fn, dialog)

        assert result is False


# ---------------------------------------------------------------------------
# Frontend log
# ---------------------------------------------------------------------------

class TestHandleFrontendLog:

    def test_debug_level_dispatched(self):
        dialog = _make_dialog()
        _, eval_fn = _capture_eval()
        payload = json.dumps({"level": "debug", "message": "test message"})

        result = handle_settings_command(f"frontend_log:{payload}", eval_fn, dialog)

        assert result is True

    def test_invalid_json_does_not_raise(self):
        dialog = _make_dialog()
        _, eval_fn = _capture_eval()

        # Should not raise even with bad JSON
        result = handle_settings_command("frontend_log:not json", eval_fn, dialog)
        assert result is True


# ---------------------------------------------------------------------------
# Prompt validate
# ---------------------------------------------------------------------------

class TestHandlePromptValidate:

    def test_valid_template_returns_valid_true(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{{ Genre }} story",
            "variables": [],
        })

        result = handle_settings_command(f"prompt_validate:{payload}", eval_fn, dialog)

        assert result is True
        result_json = _find_callback_payload(calls, "onValidationResult")
        assert result_json["valid"] is True

    def test_syntax_error_returns_valid_false(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{% if True %}",  # missing endif
            "variables": [],
        })

        handle_settings_command(f"prompt_validate:{payload}", eval_fn, dialog)

        result_json = _find_callback_payload(calls, "onValidationResult")
        assert result_json["valid"] is False

    def test_unknown_variable_produces_warning(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{{ Unknown }}",
            "variables": [],
        })

        handle_settings_command(f"prompt_validate:{payload}", eval_fn, dialog)

        result_json = _find_callback_payload(calls, "onValidationResult")
        assert result_json["valid"] is True
        assert result_json["warnings"]

    def test_known_variable_does_not_warn(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{{ Genre }}",
            "variables": [{"name": "Genre", "values": ["comedy"]}],
        })

        handle_settings_command(f"prompt_validate:{payload}", eval_fn, dialog)

        result_json = _find_callback_payload(calls, "onValidationResult")
        assert result_json["valid"] is True
        assert result_json.get("warnings", []) == []

    def test_cards_reference_returns_error(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{% for card in cards %}{{ card.word }}{% endfor %}",
            "variables": [],
        })

        handle_settings_command(f"prompt_validate:{payload}", eval_fn, dialog)

        result_json = _find_callback_payload(calls, "onValidationResult")
        assert result_json["valid"] is False
        assert "cards" in (result_json["message"] or "")


# ---------------------------------------------------------------------------
# Prompt preview
# ---------------------------------------------------------------------------

class TestHandlePromptPreview:

    def test_valid_template_returns_rendered_text_and_choices(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{{ Mood }}",
            "variables": [{"name": "Mood", "values": ["happy"], "use_in_prompt": True}],
            "prompt_card_fields": ["word", "sentence"],
        })

        result = handle_settings_command(f"prompt_preview:{payload}", eval_fn, dialog)

        assert result is True
        result_json = _find_callback_payload(calls, "onPreviewResult")
        assert "happy" in result_json["prompt_text"]
        assert "<cards>" in result_json["prompt_text"]
        assert result_json["variable_choices"] == {"Mood": "happy"}
        assert result_json["variable_choices"]["Mood"] in result_json["prompt_text"]

    def test_invalid_template_returns_error(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{% if True %}",  # missing endif
            "variables": [],
        })

        handle_settings_command(f"prompt_preview:{payload}", eval_fn, dialog)

        result_json = _find_callback_payload(calls, "onPreviewResult")
        assert result_json["prompt_text"] is None
        assert "error" in result_json

    def test_renders_prompt_with_variable_choices(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{{ Genre }} story",
            "variables": [{"name": "Genre", "values": ["comedy"], "use_in_prompt": False}],
            "prompt_card_fields": ["word", "sentence"],
        })

        handle_settings_command(f"prompt_preview:{payload}", eval_fn, dialog)

        result_json = _find_callback_payload(calls, "onPreviewResult")
        assert "comedy" in result_json["prompt_text"]
        assert result_json["variable_choices"] == {"Genre": "comedy"}

    def test_preview_appends_only_active_variables(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "Keep it about {{ Main_Subject }}.",
            "variables": [
                {"name": "Main Subject", "values": ["a missed meeting"], "use_in_prompt": True},
                {"name": "Vibe", "values": ["calm"], "use_in_prompt": False},
            ],
            "prompt_card_fields": ["word"],
        })

        handle_settings_command(f"prompt_preview:{payload}", eval_fn, dialog)

        result_json = _find_callback_payload(calls, "onPreviewResult")
        assert "Keep it about a missed meeting." in result_json["prompt_text"]
        assert "Additional story directions from selected prompt variables:" in result_json["prompt_text"]
        assert "- Main Subject: a missed meeting" in result_json["prompt_text"]
        assert "- Vibe: calm" not in result_json["prompt_text"]
        assert result_json["variable_choices"] == {
            "Main Subject": "a missed meeting",
            "Vibe": "calm",
        }


# ---------------------------------------------------------------------------
# Prompt save state
# ---------------------------------------------------------------------------

class TestHandlePromptSaveState:

    def test_reserved_name_fires_error(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({"variables": [{"name": "card", "values": ["x"]}]})

        result = handle_settings_command(f"prompt_save_state:{payload}", eval_fn, dialog)

        assert result is True
        assert any("onSaveError" in c for c in calls)

    def test_reserved_cards_name_fires_error(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({"variables": [{"name": "cards", "values": ["x"]}]})

        result = handle_settings_command(f"prompt_save_state:{payload}", eval_fn, dialog)

        assert result is True
        assert any("onSaveError" in c for c in calls)

    def test_valid_name_does_not_fire_error(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({"variables": [{"name": "Genre", "values": ["comedy"]}]})

        result = handle_settings_command(f"prompt_save_state:{payload}", eval_fn, dialog)

        assert result is True
        assert not any("onSaveError" in c for c in calls)


class TestHandlePromptResetDefaults:

    def test_returns_default_template_and_variables(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        default_config = {
            "llm": {"prompt_template": "Default {{ Genre }}", "prompt_card_fields": ["word", "sentence"]},
            "prompt_variables": [{"name": "Genre", "values": ["comedy"], "use_in_prompt": True}],
        }
        mock_mw = sys.modules["aqt"].mw
        mock_mw.addonManager.addonConfigDefaults.return_value = default_config

        result = handle_settings_command("prompt_reset_defaults", eval_fn, dialog)

        assert result is True
        payload = _find_callback_payload(calls, "onDefaultsLoaded")
        assert payload == {
            "template": "Default {{ Genre }}",
            "variables": [{"name": "Genre", "values": ["comedy"], "use_in_prompt": True}],
            "card_fields": ["word", "sentence"],
        }


# ---------------------------------------------------------------------------
# Async dispatch
# ---------------------------------------------------------------------------

class TestDispatchAsyncCmd:

    def test_test_api_dispatches_to_background_thread(self):
        dialog = _make_dialog()
        _, eval_fn = _capture_eval()
        payload = json.dumps({
            "id": "job-1",
            "op": "test_api",
            "payload": {"provider": "openai", "api_key": "sk-test", "model": "gpt-4o"},
        })

        with patch("threading.Thread") as mock_thread:
            result = handle_settings_command(f"async_cmd:{payload}", eval_fn, dialog)
            assert result is True
            mock_thread.assert_called_once()
            mock_thread.return_value.start.assert_called_once()

    def test_suggest_tweak_dispatches_to_background_thread(self):
        dialog = _make_dialog()
        _, eval_fn = _capture_eval()
        payload = json.dumps({
            "id": "job-2",
            "op": "suggest_tweak",
            "payload": {"existing_labels": ["Shorter"], "llm_config": {}},
        })

        with patch("threading.Thread") as mock_thread:
            result = handle_settings_command(f"async_cmd:{payload}", eval_fn, dialog)
            assert result is True
            mock_thread.assert_called_once()


class TestDispatchOp:
    """Test _dispatch_op for each operation type."""

    def test_test_api_calls_test_api_connection(self):
        from anki_short_story.settings.commands import _dispatch_op

        progress_calls: list[tuple] = []
        def progress(pct, msg):
            progress_calls.append((pct, msg))

        with patch("anki_short_story.story_service.test_api_connection") as mock_test:
            mock_test.return_value = "hello"
            result = _dispatch_op(
                "test_api",
                {"provider": "openai", "api_key": "sk-test", "model": "gpt-4o"},
                progress,
            )

        assert result == {"response": "hello"}
        assert len(progress_calls) == 2

    def test_suggest_tweak_calls_suggest_tweak(self):
        from anki_short_story.settings.commands import _dispatch_op

        with patch("anki_short_story.prompt_enhancer.suggest_tweak") as mock_suggest:
            mock_suggest.return_value = ("Shorter", "Make the story shorter", None)
            result = _dispatch_op(
                "suggest_tweak",
                {"existing_labels": [], "llm_config": {}},
                lambda pct, msg: None,
            )

        assert result["label"] == "Shorter"
        assert result["prompt"] == "Make the story shorter"

    def test_unknown_op_raises_value_error(self):
        import pytest

        from anki_short_story.settings.commands import _dispatch_op

        with pytest.raises(ValueError, match="Unknown async op"):
            _dispatch_op("nonexistent_op", {}, lambda pct, msg: None)


# ---------------------------------------------------------------------------
# Async cmd error handling
# ---------------------------------------------------------------------------


class TestHandleAsyncCmdErrors:
    """Test _handle_async_cmd error and success paths via the thread body."""

    def setup_method(self):
        self._mw = sys.modules["aqt"].mw
        self._mw.taskman.run_on_main.side_effect = lambda fn: fn()

    def teardown_method(self):
        self._mw.taskman.run_on_main.side_effect = None

    def test_invalid_json_payload_returns_true_no_thread(self):
        dialog = _make_dialog()
        _, eval_fn = _capture_eval()

        with patch("threading.Thread") as mock_thread:
            result = handle_settings_command("async_cmd:{{{bad", eval_fn, dialog)

        assert result is True
        mock_thread.assert_not_called()

    def test_op_exception_sends_error_to_frontend(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({"id": "job-x", "op": "test_api", "payload": {}})

        with (
            patch("threading.Thread", _ImmediateThread),
            patch("anki_short_story.settings.commands._dispatch_op", side_effect=ValueError("crash")),
        ):
            handle_settings_command(f"async_cmd:{payload}", eval_fn, dialog)

        data = _find_callback_payload(calls, "onAsyncDone")
        assert data["ok"] is False
        assert "crash" in data["error"]

    def test_op_success_sends_result_to_frontend(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({"id": "job-y", "op": "test_api", "payload": {}})

        with (
            patch("threading.Thread", _ImmediateThread),
            patch("anki_short_story.settings.commands._dispatch_op", return_value={"pong": 1}),
        ):
            handle_settings_command(f"async_cmd:{payload}", eval_fn, dialog)

        data = _find_callback_payload(calls, "onAsyncDone")
        assert data["ok"] is True
        assert data["result"] == {"pong": 1}
