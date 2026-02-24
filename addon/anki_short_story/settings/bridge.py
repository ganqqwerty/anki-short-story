"""Settings bridge — dispatches all settings_*, async_cmd, frontend_log commands.

Architecture: SETTINGS_TAB layer.

This module is the ONLY place that handles pycmd commands from the settings
Svelte UI. It must NOT import UI modules or other SETTINGS_TAB modules;
all heavy logic is dispatched lazily to the PURE layer.
"""

from __future__ import annotations

import json
import logging
import threading
import uuid
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public API — called by settings/__init__.py
# ---------------------------------------------------------------------------

def handle_settings_bridge_command(
    cmd: str,
    eval_fn: Callable[[str], None],
    dialog: Any,
) -> bool:
    """Dispatch a bridge command from the settings Svelte UI.

    Args:
        cmd: Raw bridge command string.
        eval_fn: Callable that evals JS in the settings webview.
        dialog: The SettingsDialog QDialog instance (for accept/reject).

    Returns:
        True if the command was handled, False otherwise.
    """
    if cmd.startswith("settings_save:"):
        _handle_settings_save(cmd[len("settings_save:"):], eval_fn, dialog)
        return True
    if cmd == "settings_cancel":
        dialog.reject()
        return True
    if cmd == "settings_reset_defaults":
        _handle_reset_defaults(eval_fn, dialog)
        return True
    if cmd.startswith("async_cmd:"):
        _handle_async_cmd(cmd[len("async_cmd:"):], eval_fn)
        return True
    if cmd.startswith("frontend_log:"):
        _handle_frontend_log(cmd[len("frontend_log:"):])
        return True
    return False


# ---------------------------------------------------------------------------
# Lifecycle handlers
# ---------------------------------------------------------------------------

def _handle_settings_save(
    payload_str: str,
    eval_fn: Callable[[str], None],
    dialog: Any,
) -> None:
    """Write config from Svelte and accept the dialog."""
    import logging as _logging

    from aqt import mw

    try:
        config = json.loads(payload_str)
    except json.JSONDecodeError:
        logger.error("settings_save: invalid JSON payload")
        eval_fn(f"window.onSaveError({json.dumps({'error': 'Invalid JSON payload'})})")
        return

    addon = mw.addonManager.addonFromModule(__name__)
    mw.addonManager.writeConfig(addon, config)

    # Apply log level immediately
    debug = config.get("debug_logging", False)
    root = _logging.getLogger("anki_short_story")
    root.setLevel(_logging.DEBUG if debug else _logging.INFO)

    logger.info("settings_save: config written, accepting dialog")
    dialog.accept()


def _handle_reset_defaults(
    eval_fn: Callable[[str], None],
    dialog: Any,
) -> None:
    """Show Qt confirmation; if Yes, write defaults and close dialog."""
    from aqt import mw
    from aqt.qt import QMessageBox

    addon = mw.addonManager.addonFromModule(__name__)
    defaults = mw.addonManager.addonConfigDefaults(addon)
    if defaults is None:
        QMessageBox.warning(
            dialog,
            "Reset Failed",
            "Could not load default settings (config.json not found).",
        )
        return

    result = QMessageBox.warning(
        dialog,
        "Reset All Settings",
        "This will reset <b>all</b> settings to their defaults:\n\n"
        "• API keys (OpenAI, Gemini, Anthropic, TTS)\n"
        "• Field mappings for all note types\n"
        "• Prompt template\n"
        "• TTS configuration\n"
        "• Tweak buttons\n"
        "• Story generation parameters\n\n"
        "This cannot be undone. Continue?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    if result != QMessageBox.StandardButton.Yes:
        return

    mw.addonManager.writeConfig(addon, defaults)
    dialog.reject()


# ---------------------------------------------------------------------------
# Async operation handler
# ---------------------------------------------------------------------------

def _handle_async_cmd(payload_str: str, eval_fn: Callable[[str], None]) -> None:
    """Dispatch an async operation in a background thread."""
    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        logger.error("async_cmd: invalid JSON payload")
        return

    job_id: str = payload.get("id", str(uuid.uuid4()))
    op: str = payload.get("op", "")
    op_payload: dict[str, Any] = payload.get("payload", {})

    def _progress(pct: int, message: str) -> None:
        data = json.dumps({"id": job_id, "progress": pct, "message": message})
        eval_fn(f"window.onAsyncProgress({data})")

    def _run() -> None:
        try:
            result = _dispatch_op(op, op_payload, _progress)
            data = json.dumps({"id": job_id, "ok": True, "result": result})
            eval_fn(f"window.onAsyncDone({data})")
        except Exception as exc:
            logger.exception("async_cmd %s failed", op)
            data = json.dumps({"id": job_id, "ok": False, "error": str(exc)})
            eval_fn(f"window.onAsyncDone({data})")

    threading.Thread(target=_run, daemon=True).start()


def _dispatch_op(
    op: str,
    payload: dict[str, Any],
    progress_fn: Callable[[int, str], None],
) -> Any:
    """Dispatch to the appropriate PURE layer function.

    All imports here are lazy to avoid module-level Anki/Qt deps.
    """
    if op == "test_api":
        from ..story_service import test_api_connection
        llm_cfg = {
            "provider": payload.get("provider", ""),
            "api_key": payload.get("api_key", ""),
            "model": payload.get("model", ""),
        }
        progress_fn(10, "Connecting…")
        response = test_api_connection(llm_cfg)
        progress_fn(100, "Done")
        return {"response": response}

    if op == "fetch_voices":
        from ..tts import list_voices
        provider = payload.get("provider", "")
        api_key = payload.get("api_key", "")
        progress_fn(10, "Fetching voices…")
        voices = list_voices(provider, api_key)
        progress_fn(100, "Done")
        return {"voices": voices}

    if op == "test_voice":
        from ..tts import generate_speech
        import os
        import tempfile
        from aqt import mw
        provider = payload.get("provider", "")
        api_key = payload.get("api_key", "")
        model = payload.get("model", "")
        voice = payload.get("voice", "")
        progress_fn(10, "Generating audio…")
        test_sentence = (
            "We all love good stories. "
            "Short story addon will help you in your language journey!"
        )
        temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
        os.makedirs(temp_dir, exist_ok=True)
        audio_path = generate_speech(
            test_sentence, provider, api_key, model, voice, temp_dir
        )
        progress_fn(80, "Playing…")
        from ..tts import play_audio
        play_audio(audio_path)
        progress_fn(100, "Done")
        return {"played": True}

    if op == "auto_map_field":
        from ..settings.auto_mapping import auto_map_note_type
        model_id: int = payload.get("model_id", 0)
        llm_config: dict[str, Any] = payload.get("llm_config", {})
        progress_fn(10, "Detecting fields…")
        result = auto_map_note_type(model_id, llm_config)
        progress_fn(100, "Done")
        return result

    if op == "suggest_tweak":
        from ..prompt_enhancer import suggest_tweak
        existing_labels: list[str] = payload.get("existing_labels", [])
        llm_config: dict[str, Any] = payload.get("llm_config", {})
        progress_fn(10, "Thinking…")
        suggestion = suggest_tweak(existing_labels, llm_config)
        progress_fn(100, "Done")
        return suggestion

    if op == "open_log_folder":
        import subprocess
        addon_dir: str = payload.get("addon_dir", "")
        if addon_dir:
            subprocess.Popen(["open", addon_dir])
        return {}

    raise ValueError(f"Unknown async op: {op!r}")


# ---------------------------------------------------------------------------
# Frontend log handler
# ---------------------------------------------------------------------------

def _handle_frontend_log(payload_str: str) -> None:
    """Map a frontend log message to the Python logger."""
    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        logger.warning("frontend_log: invalid JSON: %s", payload_str[:80])
        return

    level: str = payload.get("level", "info")
    message: str = payload.get("message", "")
    context: Any = payload.get("context")

    full_msg = f"[frontend] {message}"
    if context is not None:
        full_msg = f"{full_msg} | {json.dumps(context)}"

    level_map = {
        "debug": logger.debug,
        "info": logger.info,
        "warn": logger.warning,
        "error": logger.error,
    }
    log_fn = level_map.get(level, logger.info)
    log_fn(full_msg)


