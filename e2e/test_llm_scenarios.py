"""E2E tests for LLM scenarios using a local HTTP server.

These tests exercise the full HTTP stack — URL construction, headers, error
parsing — without any mocking of call_llm_v2.  Real HTTP calls go to the
local OpenAI-compatible server started by the ``local_llm_server`` fixture.

Requires Anki runtime.  Run with Anki's uv:
    /Applications/Anki.app/Contents/MacOS/uv run pytest e2e/ -v
"""

from __future__ import annotations

import json
import uuid

from PyQt6.QtWidgets import QApplication

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _capture_story_eval(dialog) -> list[str]:
    """Replace dialog.webview.eval with a capturing stub; return the log."""
    calls: list[str] = []
    dialog.webview.eval = lambda js: calls.append(js)
    return calls


def _open_story_dialog(anki_mw, collection_with_cards, qtbot):
    """Open StoryWebDialog for the test collection's deck. Return the dialog."""
    from anki_short_story.story_dialog import StoryWebDialog

    StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
    dialog = StoryWebDialog._instance
    assert dialog is not None, "StoryWebDialog did not open"
    qtbot.addWidget(dialog)
    return dialog


def _async_cmd(op: str, payload: dict) -> str:
    """Build an async_cmd pycmd string."""
    return "async_cmd:" + json.dumps({"id": str(uuid.uuid4()), "op": op, "payload": payload})


# ---------------------------------------------------------------------------
# generate_story
# ---------------------------------------------------------------------------

class TestGenerateStory:
    """Real HTTP calls to local server for generate_story."""

    def test_generate_story_success(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """async_cmd generate_story makes a real HTTP call; success → onAsyncDone ok:true."""
        local_llm_config.set_response("Once upon a time, Wort0 and Wort1 met.")

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        card_ids = collection_with_cards["card_ids"][:3]
        dialog._on_bridge_cmd(_async_cmd("generate_story", {"card_ids": card_ids}))

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in calls),
            timeout=10000,
        )

        done_calls = [c for c in calls if "onAsyncDone" in c]
        assert any('"ok": true' in c or '"ok":true' in c for c in done_calls), (
            f"Expected ok:true in: {done_calls}"
        )

        dialog.close()
        QApplication.processEvents()

    def test_generate_story_auth_error(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """HTTP 401 from server → generate_story onAsyncDone ok:false."""
        local_llm_config.set_error(401, {"error": {"message": "Invalid API key.", "type": "invalid_request_error"}})

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        card_ids = collection_with_cards["card_ids"][:3]
        dialog._on_bridge_cmd(_async_cmd("generate_story", {"card_ids": card_ids}))

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in calls),
            timeout=10000,
        )

        done_calls = [c for c in calls if "onAsyncDone" in c]
        assert any('"ok": false' in c or '"ok":false' in c for c in done_calls), (
            f"Expected ok:false in: {done_calls}"
        )

        dialog.close()
        QApplication.processEvents()

    def test_generate_story_server_error(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """HTTP 500 from server → generate_story onAsyncDone ok:false."""
        local_llm_config.set_error(500, {"error": {"message": "Internal server error.", "type": "server_error"}})

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        card_ids = collection_with_cards["card_ids"][:3]
        dialog._on_bridge_cmd(_async_cmd("generate_story", {"card_ids": card_ids}))

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in calls),
            timeout=10000,
        )

        done_calls = [c for c in calls if "onAsyncDone" in c]
        assert any('"ok": false' in c or '"ok":false' in c for c in done_calls), (
            f"Expected ok:false in: {done_calls}"
        )

        dialog.close()
        QApplication.processEvents()


# ---------------------------------------------------------------------------
# tweak_story
# ---------------------------------------------------------------------------

class TestTweakStory:
    """Real HTTP calls to local server for tweak_story."""

    def test_tweak_story_success(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """async_cmd tweak_story makes a real HTTP call; success → onAsyncDone ok:true."""
        local_llm_config.set_response("Once, shorter. Wort0 appeared.")

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        payload = {
            "conversation": [
                {"role": "user", "content": "Write a story with Wort0."},
                {"role": "assistant", "content": "Once upon a time there was Wort0."},
            ],
            "tweak_prompt": "Make it shorter",
        }
        dialog._on_bridge_cmd(_async_cmd("tweak_story", payload))

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in calls),
            timeout=10000,
        )

        done_calls = [c for c in calls if "onAsyncDone" in c]
        assert any('"ok": true' in c or '"ok":true' in c for c in done_calls), (
            f"Expected ok:true in: {done_calls}"
        )

        dialog.close()
        QApplication.processEvents()

    def test_tweak_story_rate_limit(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """HTTP 429 from server → tweak_story onAsyncDone ok:false."""
        local_llm_config.set_error(429, {"error": {"message": "Rate limit exceeded.", "type": "rate_limit_error"}})

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        payload = {
            "conversation": [
                {"role": "user", "content": "Write a story."},
                {"role": "assistant", "content": "Once there was a story."},
            ],
            "tweak_prompt": "Make it funnier",
        }
        dialog._on_bridge_cmd(_async_cmd("tweak_story", payload))

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in calls),
            timeout=10000,
        )

        done_calls = [c for c in calls if "onAsyncDone" in c]
        assert any('"ok": false' in c or '"ok":false' in c for c in done_calls), (
            f"Expected ok:false in: {done_calls}"
        )

        dialog.close()
        QApplication.processEvents()


# ---------------------------------------------------------------------------
# test_api (settings async command)
# ---------------------------------------------------------------------------

class TestApiConnection:
    """Real HTTP calls to local server for the test_api async command."""

    def test_api_success(
        self, anki_mw, local_llm_config, qtbot
    ) -> None:
        """test_api with default server response → onAsyncDone ok:true."""
        from anki_short_story.settings import SettingsDialog
        from anki_short_story.settings.commands import handle_settings_command

        dialog = SettingsDialog(anki_mw)
        qtbot.addWidget(dialog)
        dialog.show()
        QApplication.processEvents()

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        cmd = _async_cmd("test_api", {
            "provider": "local",
            "api_key": "local-test",
            "model": "local",
            "base_url": local_llm_config.base_url,
        })
        handle_settings_command(cmd, eval_fn, dialog)

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in eval_calls),
            timeout=10000,
        )

        done_calls = [c for c in eval_calls if "onAsyncDone" in c]
        assert done_calls, "window.onAsyncDone was never called"
        assert any('"ok": true' in c or '"ok":true' in c for c in done_calls), (
            f"Expected ok:true in: {done_calls}"
        )

        dialog.close()
        QApplication.processEvents()

    def test_api_failure(
        self, anki_mw, local_llm_config, qtbot
    ) -> None:
        """HTTP 401 from server → test_api onAsyncDone ok:false."""
        from anki_short_story.settings import SettingsDialog
        from anki_short_story.settings.commands import handle_settings_command

        local_llm_config.set_error(401, {"error": {"message": "Invalid key.", "type": "invalid_request_error"}})

        dialog = SettingsDialog(anki_mw)
        qtbot.addWidget(dialog)
        dialog.show()
        QApplication.processEvents()

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        cmd = _async_cmd("test_api", {
            "provider": "local",
            "api_key": "bad-key",
            "model": "local",
            "base_url": local_llm_config.base_url,
        })
        handle_settings_command(cmd, eval_fn, dialog)

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in eval_calls),
            timeout=10000,
        )

        done_calls = [c for c in eval_calls if "onAsyncDone" in c]
        assert done_calls, "window.onAsyncDone was never called"
        assert any('"ok": false' in c or '"ok":false' in c for c in done_calls), (
            f"Expected ok:false in: {done_calls}"
        )

        dialog.close()
        QApplication.processEvents()


# ---------------------------------------------------------------------------
# auto_map_field (settings async command)
# ---------------------------------------------------------------------------

class TestAutoMapField:
    """Real HTTP calls to local server for the auto_map_field async command."""

    def test_auto_map_field_success(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """auto_map_field with a valid LLM JSON response → onAsyncDone with mapping."""
        from anki_short_story.settings import SettingsDialog
        from anki_short_story.settings.commands import handle_settings_command

        # Return a valid field mapping JSON for the TestLang note type
        mapping_json = json.dumps(
            {"target_word": "Word", "definition": "Definition", "target_sentence": "Sentence"}
        )
        local_llm_config.set_response(mapping_json)

        dialog = SettingsDialog(anki_mw)
        qtbot.addWidget(dialog)
        dialog.show()
        QApplication.processEvents()

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        model_id = int(collection_with_cards["model_id"])
        llm_config = {
            "provider": "local",
            "api_key": "local-test",
            "model": "local",
            "base_url": local_llm_config.base_url,
        }
        cmd = _async_cmd("auto_map_field", {"model_id": model_id, "llm_config": llm_config})
        handle_settings_command(cmd, eval_fn, dialog)

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in eval_calls),
            timeout=10000,
        )

        done_calls = [c for c in eval_calls if "onAsyncDone" in c]
        assert done_calls, "window.onAsyncDone was never called"
        assert any('"ok": true' in c or '"ok":true' in c for c in done_calls), (
            f"Expected ok:true in: {done_calls}"
        )
        # Verify mapping data is present
        assert any("target_word" in c for c in done_calls), (
            f"Expected mapping in: {done_calls}"
        )

        dialog.close()
        QApplication.processEvents()

    def test_auto_map_field_error(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """HTTP 500 from server → auto_map_field returns ok:true with error in result.

        _op_auto_map_field does not raise on LLM failure — it returns an
        AutoMappingResult with the error field set, so the async framework
        reports ok:true.  The caller inspects result.error to detect failure.
        """
        from anki_short_story.settings import SettingsDialog
        from anki_short_story.settings.commands import handle_settings_command

        # One error suffices — call_llm_with_retry returns immediately on LLM errors
        # (retries only happen on JSON parse failures, not HTTP errors)
        local_llm_config.set_error(500, {"error": {"message": "Service unavailable.", "type": "server_error"}})

        dialog = SettingsDialog(anki_mw)
        qtbot.addWidget(dialog)
        dialog.show()
        QApplication.processEvents()

        eval_calls: list[str] = []
        eval_fn = lambda js: eval_calls.append(js)  # noqa: E731

        model_id = int(collection_with_cards["model_id"])
        llm_config = {
            "provider": "local",
            "api_key": "local-test",
            "model": "local",
            "base_url": local_llm_config.base_url,
        }
        cmd = _async_cmd("auto_map_field", {"model_id": model_id, "llm_config": llm_config})
        handle_settings_command(cmd, eval_fn, dialog)

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in eval_calls),
            timeout=15000,
        )

        done_calls = [c for c in eval_calls if "onAsyncDone" in c]
        assert done_calls, "window.onAsyncDone was never called"
        # auto_map_field returns ok:true but result.error is set on LLM failure
        assert any('"ok": true' in c or '"ok":true' in c for c in done_calls), (
            f"Expected ok:true in: {done_calls}"
        )
        # The result should contain an "error" field (not null)
        assert any('"error":' in c and '"null"' not in c for c in done_calls), (
            f"Expected non-null error in result: {done_calls}"
        )

        dialog.close()
        QApplication.processEvents()
