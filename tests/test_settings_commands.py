"""Tests for settings/commands.py — the settings pycmd dispatcher.

Tests run outside Anki via mocks in conftest.py.
"""

import json
import sys
from unittest.mock import MagicMock, patch

from anki_short_story.settings.commands import handle_settings_command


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


# ---------------------------------------------------------------------------
# Lifecycle handlers
# ---------------------------------------------------------------------------

class TestHandleSettingsSave:

    def test_writes_config_and_accepts_dialog(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        config = {"llm": {"api_key": "sk-test"}, "debug_logging": False}

        result = handle_settings_command(
            f"settings_save:{json.dumps(config)}", eval_fn, dialog
        )

        assert result is True
        mw = sys.modules["aqt"].mw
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
            "template": "{% for card in cards %}{{ card.word }}{% endfor %}",
            "variables": [],
        })

        result = handle_settings_command(f"prompt_validate:{payload}", eval_fn, dialog)

        assert result is True
        assert any("onValidationResult" in c for c in calls)
        result_json = json.loads(calls[0].split("(", 1)[1].rstrip(")"))
        assert result_json["valid"] is True

    def test_syntax_error_returns_valid_false(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{% for card in cards %}",  # missing endfor
            "variables": [],
        })

        handle_settings_command(f"prompt_validate:{payload}", eval_fn, dialog)

        result_json = json.loads(calls[0].split("(", 1)[1].rstrip(")"))
        assert result_json["valid"] is False


# ---------------------------------------------------------------------------
# Prompt preview
# ---------------------------------------------------------------------------

class TestHandlePromptPreview:

    def test_valid_template_returns_rendered_text_and_choices(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{{ Mood }}",
            "variables": [{"name": "Mood", "values": ["happy"]}],
        })

        result = handle_settings_command(f"prompt_preview:{payload}", eval_fn, dialog)

        assert result is True
        assert any("onPreviewResult" in c for c in calls)
        result_json = json.loads(calls[0].split("(", 1)[1].rstrip(")"))
        assert result_json["prompt_text"] == "happy"
        assert result_json["variable_choices"] == {"Mood": "happy"}
        # Choices must match what was rendered
        assert result_json["prompt_text"] == result_json["variable_choices"]["Mood"]

    def test_invalid_template_returns_error(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({
            "template": "{% for card in cards %}",  # missing endfor
            "variables": [],
        })

        handle_settings_command(f"prompt_preview:{payload}", eval_fn, dialog)

        result_json = json.loads(calls[0].split("(", 1)[1].rstrip(")"))
        assert result_json["prompt_text"] is None
        assert "error" in result_json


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

    def test_valid_name_does_not_fire_error(self):
        dialog = _make_dialog()
        calls, eval_fn = _capture_eval()
        payload = json.dumps({"variables": [{"name": "Genre", "values": ["comedy"]}]})

        result = handle_settings_command(f"prompt_save_state:{payload}", eval_fn, dialog)

        assert result is True
        assert not any("onSaveError" in c for c in calls)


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
