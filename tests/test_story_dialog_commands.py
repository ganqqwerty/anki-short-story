"""Tests for story_dialog_commands.py - story dialog pycmd command handling."""

import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from anki_short_story.story_dialog_commands import (
    _parse_json_command,
    handle_story_command,
)


class _ImmediateThread:
    """Run background-thread targets synchronously during tests."""

    def __init__(self, target, daemon=True):
        self._target = target

    def start(self):
        self._target()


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


class TestParseJsonCommand:
    """Test JSON command payload parsing."""

    def test_valid_json(self):
        cmd = 'generate_story:[1, 2, 3]'
        raw, parsed = _parse_json_command(cmd, "generate_story:")
        assert raw == "[1, 2, 3]"
        assert parsed == [1, 2, 3]

    def test_valid_json_dict(self):
        cmd = 'tweak_story:{"prompt": "test", "story": "old"}'
        raw, parsed = _parse_json_command(cmd, "tweak_story:")
        assert raw == '{"prompt": "test", "story": "old"}'
        assert parsed == {"prompt": "test", "story": "old"}

    def test_invalid_json(self):
        cmd = "generate_story:not valid json"
        raw, parsed = _parse_json_command(cmd, "generate_story:")
        assert raw == "not valid json"
        assert parsed is None

    def test_empty_payload(self):
        cmd = "generate_story:"
        raw, parsed = _parse_json_command(cmd, "generate_story:")
        assert raw == ""
        assert parsed is None


class TestDispatchBridgeCommand:
    """Test bridge command routing and dispatch."""

    def test_open_browser_valid_card_id(self):
        eval_fn = MagicMock()
        cmd = "open_browser:12345"

        with patch("anki_short_story.story_dialog_commands.open_browser") as mock_open:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_open.assert_called_once_with(12345)

    def test_open_browser_invalid_card_id(self):
        eval_fn = MagicMock()
        cmd = "open_browser:not_a_number"

        with patch("anki_short_story.story_dialog_commands.open_browser") as mock_open:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_open.assert_not_called()

    def test_tts_download(self):
        eval_fn = MagicMock()
        cmd = "tts_download:/path/to/audio.mp3"

        with patch("anki_short_story.story_dialog_commands._handle_tts_download") as mock_dl:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_dl.assert_called_once_with("/path/to/audio.mp3")

    def test_unknown_command(self):
        eval_fn = MagicMock()
        cmd = "unknown_command:payload"

        result = handle_story_command(cmd, eval_fn)

        assert result is False

    def test_async_cmd_dispatched(self):
        eval_fn = MagicMock()
        cmd = 'async_cmd:{"id":"j1","op":"refresh_cards","payload":{}}'

        with patch("anki_short_story.story_dialog_commands._handle_async_cmd") as mock_async:
            result = handle_story_command(cmd, eval_fn, deck_id=42)

            assert result is True
            mock_async.assert_called_once()

    def test_frontend_log_dispatched(self):
        eval_fn = MagicMock()
        cmd = 'frontend_log:{"level":"info","message":"hi"}'

        with patch("anki_short_story.story_dialog_commands._handle_frontend_log") as mock_log:
            result = handle_story_command(cmd, eval_fn)

            assert result is True
            mock_log.assert_called_once()

    def test_open_settings_dispatched(self):
        eval_fn = MagicMock()

        with patch("anki_short_story.story_dialog_commands._handle_open_settings") as mock_settings:
            result = handle_story_command("open_settings", eval_fn)

            assert result is True
            mock_settings.assert_called_once()

    def test_toggle_view_mode_dispatched(self):
        eval_fn = MagicMock()

        with patch("anki_short_story.story_dialog_commands._handle_toggle_view_mode") as mock_toggle:
            result = handle_story_command("toggle_view_mode", eval_fn, deck_id=123)

            assert result is True
            mock_toggle.assert_called_once_with()


class TestHandleTtsDownload:
    """Test _handle_tts_download directly (no background thread)."""

    def test_file_not_found_logs_warning(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        with (
            patch("os.path.isfile", return_value=False),
            patch("anki_short_story.story_dialog_commands.logger") as mock_logger,
        ):
            _handle_tts_download("/no/such/file.mp3")

        mock_logger.warning.assert_called_once()
        assert "not found" in mock_logger.warning.call_args[0][0]

    def test_user_cancels_dialog_no_copy(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        with (
            patch("os.path.isfile", return_value=True),
            patch("aqt.qt.QFileDialog") as mock_qfd,
            patch("shutil.copy2") as mock_copy,
        ):
            mock_qfd.getSaveFileName.return_value = ("", "")
            _handle_tts_download("/audio.mp3")

        mock_copy.assert_not_called()

    def test_successful_copy(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        with (
            patch("os.path.isfile", return_value=True),
            patch("aqt.qt.QFileDialog") as mock_qfd,
            patch("shutil.copy2") as mock_copy,
        ):
            mock_qfd.getSaveFileName.return_value = ("/out.mp3", "")
            _handle_tts_download("/audio.mp3")

        mock_copy.assert_called_once_with("/audio.mp3", "/out.mp3")

    def test_os_error_on_copy_logs_warning(self):
        from anki_short_story.story_dialog_commands import _handle_tts_download

        with (
            patch("os.path.isfile", return_value=True),
            patch("aqt.qt.QFileDialog") as mock_qfd,
            patch("shutil.copy2", side_effect=OSError("disk full")),
            patch("anki_short_story.story_dialog_commands.logger") as mock_logger,
        ):
            mock_qfd.getSaveFileName.return_value = ("/out.mp3", "")
            _handle_tts_download("/audio.mp3")

        mock_logger.warning.assert_called()
        assert "Failed to save" in mock_logger.warning.call_args[0][0]


class TestOpenBrowserAndSettings:
    """Test open_browser and _handle_open_settings."""

    def test_open_browser_calls_browser_show(self):
        from anki_short_story.story_dialog_commands import open_browser

        mock_browser_instance = MagicMock()
        browser_ctor = MagicMock(return_value=mock_browser_instance)

        with patch.object(sys.modules["aqt.browser"], "Browser", browser_ctor):
            open_browser(12345)

        browser_ctor.assert_called_once()
        mock_browser_instance.show.assert_called_once()

    def test_handle_open_settings_schedules_dialog(self):
        from anki_short_story.story_dialog_commands import _handle_open_settings

        mock_timer = MagicMock()
        with patch.dict(sys.modules, {"aqt.qt": MagicMock(QTimer=mock_timer)}):
            _handle_open_settings()

        mock_timer.singleShot.assert_called_once()
        assert mock_timer.singleShot.call_args[0][0] == 0

    def test_handle_open_settings_calls_on_settings_closed(self):
        """After settings dialog closes, the on_settings_closed callback fires."""
        from anki_short_story.story_dialog_commands import _handle_open_settings

        mock_timer = MagicMock()
        reload_cb = MagicMock()

        with patch.dict(sys.modules, {"aqt.qt": MagicMock(QTimer=mock_timer)}):
            _handle_open_settings(on_settings_closed=reload_cb)

        # Extract the deferred callback
        callback = mock_timer.singleShot.call_args[0][1]

        with patch("anki_short_story.settings.SettingsDialog") as mock_sd:
            callback()
            mock_sd.assert_called_once()
            mock_sd.return_value.exec.assert_called_once()
            reload_cb.assert_called_once()

    def test_handle_open_settings_no_callback_when_none(self):
        """No error when on_settings_closed is None."""
        from anki_short_story.story_dialog_commands import _handle_open_settings

        mock_timer = MagicMock()

        with patch.dict(sys.modules, {"aqt.qt": MagicMock(QTimer=mock_timer)}):
            _handle_open_settings(on_settings_closed=None)

        callback = mock_timer.singleShot.call_args[0][1]

        with patch("anki_short_story.settings.SettingsDialog"):
            callback()  # Should not raise


class TestGetTtsTempDir:
    """Test _get_tts_temp_dir."""

    def test_returns_profile_subfolder_and_creates_dir(self):
        from anki_short_story.story_dialog_commands import _get_tts_temp_dir

        mw = sys.modules["aqt"].mw
        mw.pm.profileFolder.return_value = "/profile"

        with patch("os.makedirs") as mock_makedirs:
            result = _get_tts_temp_dir()

        assert result == os.path.join("/profile", "temp", "anki_short_story")
        mock_makedirs.assert_called_once_with(result, exist_ok=True)


class TestAsyncCommandBridge:
    """Test async bridge callbacks exposed to the Svelte UI."""

    def test_invalid_json_logs_error_without_eval_callback(self):
        from anki_short_story.story_dialog_commands import _handle_async_cmd

        calls, eval_fn = _capture_eval()

        with patch("anki_short_story.story_dialog_commands.logger") as mock_logger:
            _handle_async_cmd("not json", eval_fn, deck_id=7)

        assert calls == []
        mock_logger.error.assert_called_once()

    def test_success_emits_progress_and_done_payloads(self):
        from anki_short_story.story_dialog_commands import _handle_async_cmd

        calls, eval_fn = _capture_eval()

        def _dispatch(op, payload, progress_fn, deck_id):
            assert op == "refresh_cards"
            assert payload == {"limit": 3}
            assert deck_id == 42
            progress_fn(25, "Working...")
            return {"cards": [{"card_id": 1}]}

        with (
            patch("anki_short_story.story_dialog_commands._dispatch_async_op", side_effect=_dispatch),
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
        ):
            _handle_async_cmd(
                json.dumps({"id": "job-1", "op": "refresh_cards", "payload": {"limit": 3}}),
                eval_fn,
                deck_id=42,
            )

        progress = _find_callback_payload(calls, "onAsyncProgress")
        done = _find_callback_payload(calls, "onAsyncDone")

        assert progress == {"id": "job-1", "progress": 25, "message": "Working..."}
        assert done == {
            "id": "job-1",
            "ok": True,
            "result": {"cards": [{"card_id": 1}]},
        }

    def test_failure_emits_error_payload(self):
        from anki_short_story.story_dialog_commands import _handle_async_cmd

        calls, eval_fn = _capture_eval()

        with (
            patch(
                "anki_short_story.story_dialog_commands._dispatch_async_op",
                side_effect=RuntimeError("boom"),
            ),
            patch("anki_short_story.story_dialog_commands.threading.Thread", _ImmediateThread),
        ):
            _handle_async_cmd(
                json.dumps({"id": "job-2", "op": "generate_story", "payload": {}}),
                eval_fn,
                deck_id=9,
            )

        done = _find_callback_payload(calls, "onAsyncDone")
        assert done == {"id": "job-2", "ok": False, "error": "boom"}


class TestStoryAsyncOperations:
    """Test behavior contracts for each async operation."""

    def test_generate_story_plain_mode_returns_freeform_payload(self):
        from anki_short_story.story_dialog_commands import _op_generate_story

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"annotated_mode": False}
        progress_fn = MagicMock()

        with (
            patch(
                "anki_short_story.story_service.get_card_data_by_ids",
                return_value=[{"card_id": 1, "word": "Haus"}],
            ) as mock_get_cards,
            patch(
                "anki_short_story.story_service.generate_story",
                return_value=("Story text", "Prompt text", None, False),
            ) as mock_generate,
            patch("anki_short_story.story_service.get_last_story_data", return_value=None),
            patch("anki_short_story.story_service.get_last_card_map", return_value=None),
            patch("anki_short_story.story_service.get_last_raw_llm_answer", return_value="Raw story answer"),
        ):
            result = _op_generate_story({"card_ids": [1]}, progress_fn, deck_id=77)

        assert result == {
            "story": "Story text",
            "conversation": [
                {"role": "user", "content": "Prompt text"},
                {"role": "assistant", "content": "Story text"},
            ],
            "truncated": False,
            "raw_llm_answer": "Raw story answer",
        }
        mock_get_cards.assert_called_once_with(mw.col, {"annotated_mode": False}, [1])
        mock_generate.assert_called_once_with(
            mw.col,
            {"annotated_mode": False},
            deck_id=77,
            card_data=[{"card_id": 1, "word": "Haus"}],
        )
        assert progress_fn.call_args_list == [((10, "Preparing cards..."),), ((30, "Generating story..."),), ((100, "Done"),)]

    def test_generate_story_annotated_mode_preserves_structured_metadata(self):
        from anki_short_story.story_dialog_commands import _op_generate_story

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"annotated_mode": True}
        progress_fn = MagicMock()
        card_map = {1: {"word": "Haus"}}
        story_data = {"paragraphs": []}

        with (
            patch(
                "anki_short_story.story_service.get_card_data_by_ids",
                return_value=[{"card_id": 1, "word": "Haus"}],
            ),
            patch(
                "anki_short_story.story_service.generate_story",
                return_value=("Annotated story", "Prompt text", None, True),
            ),
            patch("anki_short_story.story_service.get_last_story_data", return_value=story_data),
            patch("anki_short_story.story_service.get_last_card_map", return_value=card_map),
            patch("anki_short_story.story_service.get_last_visible_cards", return_value=None),
            patch("anki_short_story.story_service.get_last_raw_llm_answer", return_value='{"paragraphs":[]}'),
        ):
            result = _op_generate_story({"card_ids": [1]}, progress_fn, deck_id=77)

        assert result["annotated"] is True
        assert result["raw_llm_answer"] == '{"paragraphs":[]}'
        assert result["story_data"] == story_data
        assert result["story_text"] == "Annotated story"
        assert result["card_map"] == card_map
        assert result["conversation"] == [
            {
                "role": "user",
                "content": "Prompt text",
                "visible_cards": [{"card_id": 1, "word": "Haus", "definition": "", "sentence": ""}],
            },
            {"role": "assistant", "content": "Annotated story"},
        ]
        assert result["truncated"] is True
        assert "Story was cut short by the token limit" in result["story"]

    def test_generate_story_annotated_mode_uses_service_visible_cards_without_explicit_card_ids(self):
        from anki_short_story.story_dialog_commands import _op_generate_story

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"annotated_mode": True}
        progress_fn = MagicMock()
        card_map = {11: {"word": "Haus"}}
        story_data = {"paragraphs": []}
        visible_cards = [{"card_id": 11, "word": "Haus", "definition": "house", "sentence": "Das Haus."}]

        with (
            patch("anki_short_story.story_service.get_card_data_by_ids") as mock_get_cards,
            patch(
                "anki_short_story.story_service.generate_story",
                return_value=("Annotated story", "Prompt text", None, False),
            ),
            patch("anki_short_story.story_service.get_last_story_data", return_value=story_data),
            patch("anki_short_story.story_service.get_last_card_map", return_value=card_map),
            patch("anki_short_story.story_service.get_last_visible_cards", return_value=visible_cards),
            patch("anki_short_story.story_service.get_last_raw_llm_answer", return_value='{"paragraphs":[]}'),
        ):
            result = _op_generate_story({}, progress_fn, deck_id=77)

        mock_get_cards.assert_not_called()
        assert result["conversation"] == [
            {
                "role": "user",
                "content": "Prompt text",
                "visible_cards": visible_cards,
            },
            {"role": "assistant", "content": "Annotated story"},
        ]
        assert result["annotated"] is True

    def test_tweak_story_plain_mode_returns_updated_conversation_only(self):
        from anki_short_story.story_dialog_commands import _op_tweak_story

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"annotated_mode": False}
        progress_fn = MagicMock()
        conversation = [{"role": "assistant", "content": "Old story"}]
        updated_conversation = conversation + [{"role": "user", "content": "More suspense"}]

        with (
            patch(
                "anki_short_story.story_service.refine_story",
                return_value=("New story", updated_conversation, None, False),
            ) as mock_refine,
            patch("anki_short_story.story_service.get_last_story_data", return_value=None),
            patch("anki_short_story.story_service.get_last_card_map", return_value=None),
            patch("anki_short_story.story_service.get_last_raw_llm_answer", return_value="Raw tweak answer"),
        ):
            result = _op_tweak_story(
                {"conversation": conversation, "tweak_prompt": "More suspense"},
                progress_fn,
                deck_id=3,
            )

        assert result == {
            "story": "New story",
            "conversation": updated_conversation,
            "truncated": False,
            "raw_llm_answer": "Raw tweak answer",
        }
        mock_refine.assert_called_once_with(
            {"annotated_mode": False},
            conversation,
            "More suspense",
        )
        assert progress_fn.call_args_list == [((10, "Refining story..."),), ((100, "Done"),)]

    def test_tweak_story_annotated_mode_keeps_story_data_and_card_map(self):
        from anki_short_story.story_dialog_commands import _op_tweak_story

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"annotated_mode": True}
        progress_fn = MagicMock()
        card_map = {1: {"word": "Haus"}}
        story_data = {"paragraphs": [{"sentences": []}]}

        with (
            patch(
                "anki_short_story.story_service.refine_story",
                return_value=("Updated annotated story", [{"role": "assistant", "content": "Updated"}], None, False),
            ),
            patch("anki_short_story.story_service.get_last_story_data", return_value=story_data),
            patch("anki_short_story.story_service.get_last_card_map", return_value=card_map),
            patch("anki_short_story.story_service.get_last_raw_llm_answer", return_value='{"updated":true}'),
        ):
            result = _op_tweak_story(
                {
                    "conversation": [{"role": "assistant", "content": "Original"}],
                    "tweak_prompt": "Use simpler words",
                },
                progress_fn,
                deck_id=8,
            )

        assert result["annotated"] is True
        assert result["raw_llm_answer"] == '{"updated":true}'
        assert result["story_data"] == story_data
        assert result["story_text"] == "Updated annotated story"
        assert result["card_map"] == card_map

    def test_refresh_cards_forwards_filters_and_deck_id(self):
        from anki_short_story.story_dialog_commands import _op_refresh_cards

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_selection": {"strategy": "random"}}
        progress_fn = MagicMock()

        with patch(
            "anki_short_story.story_service.get_cards_for_story_with_strategy",
            return_value=([{"card_id": 11}], []),
        ) as mock_refresh:
            result = _op_refresh_cards(
                {
                    "strategy": "least_recent",
                    "days_back": 14,
                    "suspended": "include",
                    "limit": 5,
                },
                progress_fn,
                deck_id=55,
            )

        assert result == {"cards": [{"card_id": 11}]}
        mock_refresh.assert_called_once_with(
            mw.col,
            {"card_selection": {"strategy": "random"}},
            strategy="least_recent",
            days_back=14,
            suspended="include",
            limit=5,
            deck_id=55,
        )
        assert progress_fn.call_args_list == [((10, "Fetching cards..."),), ((100, "Done"),)]

    def test_regenerate_hobo_prompt_returns_prompt_metadata(self):
        from anki_short_story.story_dialog_commands import _op_regenerate_hobo_prompt

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {
            "llm": {"prompt_template": "Tell a story"},
            "prompt_variables": [],
            "target_language": "German",
            "translation_language": "English",
        }
        progress_fn = MagicMock()
        providers = [
            SimpleNamespace(
                name="Provider",
                url="https://provider.example",
                supports_prefill=True,
                prefilled_url="https://provider.example/prefilled",
            )
        ]

        with (
            patch(
                "anki_short_story.story_service.get_card_data_by_ids",
                return_value=[{"card_id": 1, "word": "Haus"}],
            ),
            patch(
                "anki_short_story.story_service.render_story_prompt",
                return_value="Rendered prompt",
            ),
            patch("anki_short_story.hobo_mode.generate_provider_urls", return_value=providers),
            patch("anki_short_story.hobo_mode.is_prompt_too_long", return_value=(True, 12001)),
        ):
            result = _op_regenerate_hobo_prompt({"card_ids": [1]}, progress_fn, deck_id=4)

        assert result == {
            "prompt": "Rendered prompt",
            "provider_urls": [
                {
                    "name": "Provider",
                    "url": "https://provider.example",
                    "supports_prefill": True,
                    "prefilled_url": "https://provider.example/prefilled",
                }
            ],
            "prompt_too_long": True,
            "prompt_length": 12001,
        }

    def test_regenerate_hobo_prompt_returns_actionable_error_for_invalid_template(self):
        from anki_short_story.story_dialog_commands import _op_regenerate_hobo_prompt

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {
            "llm": {"prompt_template": "Tell a story"},
            "prompt_variables": [],
            "target_language": "German",
            "translation_language": "English",
        }
        progress_fn = MagicMock()

        with (
            patch("anki_short_story.story_service.get_card_data_by_ids", return_value=[]),
            patch("anki_short_story.story_service.render_story_prompt", return_value=None),
            patch("anki_short_story.hobo_mode.generate_provider_urls", return_value=[]),
            patch("anki_short_story.hobo_mode.is_prompt_too_long", return_value=(False, 0)),
        ):
            result = _op_regenerate_hobo_prompt({"card_ids": []}, progress_fn, deck_id=4)

        assert result["prompt"].startswith("Error: Invalid prompt template.")
        assert result["provider_urls"] == []
        assert result["prompt_too_long"] is False
        assert result["prompt_length"] == 0

    def test_regenerate_hobo_prompt_returns_actionable_error_for_missing_languages(self):
        from anki_short_story.story_dialog_commands import _op_regenerate_hobo_prompt

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {
            "llm": {"prompt_template": "Tell a story"},
            "prompt_variables": [],
            "target_language": "",
            "translation_language": "English",
        }
        progress_fn = MagicMock()

        with patch(
            "anki_short_story.story_service.get_card_data_by_ids",
            return_value=[{"card_id": 1, "word": "Haus"}],
        ):
            result = _op_regenerate_hobo_prompt({"card_ids": [1]}, progress_fn, deck_id=4)

        assert "Settings -> Prompt" in result["prompt"]
        assert result["provider_urls"] == []
        assert result["prompt_too_long"] is False
        assert result["prompt_length"] == 0

    def test_regenerate_hobo_prompt_uses_shared_active_variable_block(self):
        from anki_short_story.story_dialog_commands import _op_regenerate_hobo_prompt
        from anki_short_story.story_service import render_story_prompt

        mw = sys.modules["aqt"].mw
        config = {
            "llm": {
                "prompt_template": "Keep it about {{ Main_Subject }}.",
                "prompt_card_fields": ["word"],
            },
            "prompt_variables": [
                {"name": "Main Subject", "values": ["a missed meeting"], "use_in_prompt": True},
                {"name": "Vibe", "values": ["calm"], "use_in_prompt": False},
            ],
            "target_language": "German",
            "translation_language": "English",
        }
        mw.addonManager.getConfig.return_value = config
        progress_fn = MagicMock()
        cards = [{"card_id": 1, "word": "Haus"}]

        with (
            patch(
                "anki_short_story.story_service.get_card_data_by_ids",
                return_value=cards,
            ),
            patch("anki_short_story.hobo_mode.generate_provider_urls", return_value=[]),
            patch("anki_short_story.hobo_mode.is_prompt_too_long", return_value=(False, 0)),
        ):
            result = _op_regenerate_hobo_prompt({"card_ids": [1]}, progress_fn, deck_id=4)

        assert "Keep it about a missed meeting." in result["prompt"]
        assert "Additional story directions from selected prompt variables:" in result["prompt"]
        assert "- Main Subject: a missed meeting" in result["prompt"]
        assert "- Vibe: calm" not in result["prompt"]
        assert result["prompt"] == render_story_prompt(
            cards,
            "Keep it about {{ Main_Subject }}.",
            config=config,
        )

    def test_tts_play_returns_base64_audio_and_saved_path(self):
        from anki_short_story.story_dialog_commands import _op_tts_play

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {
            "tts": {
                "provider": "elevenlabs",
                "elevenlabs": {"voice_name": "Amy"},
            }
        }
        progress_fn = MagicMock()

        with (
            patch(
                "anki_short_story.tts.generate_speech",
                return_value=(b"audio-bytes", None),
            ),
            patch("anki_short_story.tts.get_audio_mime_type", return_value="audio/mpeg"),
            patch("anki_short_story.story_dialog_commands._get_tts_temp_dir", return_value="/tmp/tts"),
            patch("anki_short_story.tts.cleanup_tts_files") as mock_cleanup,
            patch("anki_short_story.tts.save_tts_audio", return_value="/tmp/tts/story.mp3") as mock_save,
        ):
            result = _op_tts_play({"text": "Hallo"}, progress_fn, deck_id=6)

        assert result == {
            "audio_base64": "YXVkaW8tYnl0ZXM=",
            "mime_type": "audio/mpeg",
            "file_path": "/tmp/tts/story.mp3",
        }
        mock_cleanup.assert_called_once_with("/tmp/tts")
        mock_save.assert_called_once_with(b"audio-bytes", "/tmp/tts", "Amy", is_wav=False)
        assert progress_fn.call_args_list == [((10, "Generating audio..."),), ((100, "Done"),)]

    def test_tts_play_requires_text(self):
        from anki_short_story.story_dialog_commands import _op_tts_play

        with patch("anki_short_story.story_dialog_commands._get_tts_temp_dir") as mock_temp_dir:
            try:
                _op_tts_play({"text": ""}, MagicMock(), deck_id=1)
            except ValueError as exc:
                assert str(exc) == "No text provided for TTS"
            else:
                raise AssertionError("Expected ValueError for empty TTS text")

        mock_temp_dir.assert_not_called()


class TestFrontendLogging:
    """Test frontend log mapping into the Python logger."""

    def test_warn_level_includes_context_json(self):
        from anki_short_story.story_dialog_commands import _handle_frontend_log

        with patch("anki_short_story.story_dialog_commands.logger") as mock_logger:
            _handle_frontend_log(
                json.dumps(
                    {
                        "level": "warn",
                        "message": "API request failed",
                        "context": {"status": 500},
                    }
                )
            )

        mock_logger.warning.assert_called_once_with(
            '[frontend] API request failed | {"status": 500}'
        )


class TestToggleViewMode:
    """Test toggle_view_mode command dispatch and handler."""

    def test_toggle_switches_compact_to_detailed(self):
        """Handler flips card_view_mode from compact to detailed and saves."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "compact"}
        mw.addonManager.writeConfig.reset_mock()

        _handle_toggle_view_mode()

        mw.addonManager.writeConfig.assert_called_once()
        saved_config = mw.addonManager.writeConfig.call_args[0][1]
        assert saved_config["card_view_mode"] == "detailed"

    def test_toggle_switches_detailed_to_compact(self):
        """Handler flips card_view_mode from detailed to compact and saves."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "detailed"}
        mw.addonManager.writeConfig.reset_mock()

        _handle_toggle_view_mode()

        mw.addonManager.writeConfig.assert_called_once()
        saved_config = mw.addonManager.writeConfig.call_args[0][1]
        assert saved_config["card_view_mode"] == "compact"

    def test_toggle_is_config_only(self):
        """Toggle only persists config — no eval_fn call (Svelte handles UI)."""
        from anki_short_story.story_dialog_commands import _handle_toggle_view_mode

        mw = sys.modules["aqt"].mw
        mw.addonManager.getConfig.return_value = {"card_view_mode": "compact"}
        mw.addonManager.writeConfig.reset_mock()

        # Handler takes no eval_fn — confirm it only does config persistence
        _handle_toggle_view_mode()

        mw.addonManager.writeConfig.assert_called_once()
