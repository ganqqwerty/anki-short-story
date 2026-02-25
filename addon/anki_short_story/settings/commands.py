"""Settings command dispatcher — handles all pycmd() commands from the settings UI.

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

def handle_settings_command(
    cmd: str,
    eval_fn: Callable[[str], None],
    dialog: Any,
) -> bool:
    """Dispatch a pycmd command from the settings Svelte UI.

    Args:
        cmd: Raw command string from pycmd().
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
    if cmd.startswith("prompt_save_state:"):
        _handle_prompt_save_state(cmd[len("prompt_save_state:"):], eval_fn)
        return True
    if cmd.startswith("prompt_validate:"):
        _handle_prompt_validate(cmd[len("prompt_validate:"):], eval_fn)
        return True
    if cmd.startswith("prompt_preview:"):
        _handle_prompt_preview(cmd[len("prompt_preview:"):], eval_fn)
        return True
    if cmd == "prompt_reset_defaults":
        _handle_prompt_reset_defaults(eval_fn)
        return True
    if cmd.startswith("prompt_js_error:"):
        logger.error("prompt_js_error: %s", cmd[len("prompt_js_error:"):])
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
    from aqt import mw

    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        logger.error("async_cmd: invalid JSON payload")
        return

    job_id: str = payload.get("id", str(uuid.uuid4()))
    op: str = payload.get("op", "")
    op_payload: dict[str, Any] = payload.get("payload", {})

    def _main_eval(js: str) -> None:
        """Schedule a JS eval on the main Qt thread (safe to call from any thread)."""
        mw.taskman.run_on_main(lambda: eval_fn(js))

    def _progress(pct: int, message: str) -> None:
        data = json.dumps({"id": job_id, "progress": pct, "message": message})
        _main_eval(f"window.onAsyncProgress({data})")

    def _run() -> None:
        try:
            result = _dispatch_op(op, op_payload, _progress)
            data = json.dumps({"id": job_id, "ok": True, "result": result})
            _main_eval(f"window.onAsyncDone({data})")
        except Exception as exc:
            logger.exception("async_cmd %s failed", op)
            data = json.dumps({"id": job_id, "ok": False, "error": str(exc)})
            _main_eval(f"window.onAsyncDone({data})")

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
        voices, error = list_voices(provider, {"api_key": api_key})
        progress_fn(100, "Done")
        if error:
            raise RuntimeError(error)
        return voices

    if op == "test_voice":
        from ..tts import generate_speech, save_tts_audio
        import os
        from aqt import mw
        from aqt.sound import av_player
        provider = payload.get("provider", "")
        api_key = payload.get("api_key", "")
        model = payload.get("model", "")
        voice = payload.get("voice", "")
        progress_fn(10, "Generating audio…")
        test_sentence = (
            "We all love good stories. "
            "Short story addon will help you in your language journey!"
        )
        provider_config: dict[str, str] = {"api_key": api_key, "model": model}
        if provider == "elevenlabs":
            provider_config["voice_id"] = voice
        else:
            provider_config["voice"] = voice
        tts_config = {"provider": provider, provider: provider_config}
        audio_bytes, error = generate_speech(test_sentence, tts_config)
        if error or audio_bytes is None:
            raise RuntimeError(error or "No audio generated")
        temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
        is_wav = provider == "gemini"
        audio_path = save_tts_audio(audio_bytes, temp_dir, voice, is_wav=is_wav)
        progress_fn(80, "Playing…")
        av_player.play_file(audio_path)
        progress_fn(100, "Done")
        return {"played": True}

    if op == "auto_map_field":
        from aqt import mw
        from ..settings.auto_mapping import auto_map_note_type
        model_id: int = payload.get("model_id", 0)
        llm_config: dict[str, Any] = payload.get("llm_config", {})
        progress_fn(10, "Detecting fields…")
        result = auto_map_note_type(mw.col, model_id, llm_config)
        progress_fn(100, "Done")
        return {
            "model_id": result.model_id,
            "model_name": result.model_name,
            "mapping": {
                "target_word": result.mapping.target_word,
                "definition": result.mapping.definition,
                "target_sentence": result.mapping.target_sentence,
            } if result.mapping else None,
            "not_language": result.not_language,
            "error": result.error,
        }

    if op == "suggest_tweak":
        from ..prompt_enhancer import suggest_tweak
        existing_labels: list[str] = payload.get("existing_labels", [])
        llm_config: dict[str, Any] = payload.get("llm_config", {})
        progress_fn(10, "Thinking…")
        label, tweak_prompt, error = suggest_tweak(existing_labels, llm_config)
        progress_fn(100, "Done")
        if error:
            raise RuntimeError(error)
        return {"label": label, "prompt": tweak_prompt}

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


# ---------------------------------------------------------------------------
# Prompt tab handlers (migrated from settings/prompt_tab.py in Phase 1)
# ---------------------------------------------------------------------------

def _handle_prompt_save_state(
    payload_str: str,
    eval_fn: Callable[[str], None],
) -> None:
    """Fire-and-forget state sync from the prompt tab Svelte UI.

    In the pull-model architecture the real save goes via settings_save.
    This handler validates reserved names and fires onSaveError if needed.
    """
    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        logger.debug("prompt_save_state: JSON decode error")
        return

    variables: list[dict[str, Any]] = payload.get("variables", [])
    for var in variables:
        name = var.get("name", "")
        if name.lower() == "card":
            error_payload = {"error": 'Variable name "card" is reserved.'}
            eval_fn(f"window.onSaveError({json.dumps(error_payload)})")
            return

    logger.debug(
        "prompt_save_state: received (pull-model; real save via settings_save)",
    )


def _handle_prompt_validate(
    payload_str: str,
    eval_fn: Callable[[str], None],
) -> None:
    """Validate a prompt template and return result via window.onValidationResult."""
    from ..prompt_validator import validate_template

    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        result: dict[str, Any] = {"valid": False, "message": "Invalid JSON payload"}
        eval_fn(f"window.onValidationResult({json.dumps(result)})")
        return

    template_str: str = payload.get("template", "")
    variables: list[dict[str, Any]] = payload.get("variables", [])
    variable_names = frozenset(v.get("name", "") for v in variables if v.get("name"))

    validation = validate_template(template_str, prompt_variable_names=variable_names)
    result = {
        "valid": validation.valid,
        "message": validation.error_message,
        "warnings": validation.warnings,
    }
    eval_fn(f"window.onValidationResult({json.dumps(result)})")


def _handle_prompt_preview(
    payload_str: str,
    eval_fn: Callable[[str], None],
) -> None:
    """Render a prompt preview and return result via window.onPreviewResult."""
    from ..story_service import _build_variable_context, render_prompt_preview

    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        result: dict[str, Any] = {"error": "Invalid JSON payload", "prompt_text": None}
        eval_fn(f"window.onPreviewResult({json.dumps(result)})")
        return

    template_str: str = payload.get("template", "")
    variables: list[dict[str, Any]] = payload.get("variables", [])

    rendered = render_prompt_preview(template_str, variables)
    if rendered is None:
        result = {"error": "Invalid template — could not render.", "prompt_text": None}
    else:
        choices = _build_variable_context({"prompt_variables": variables})
        result = {"prompt_text": rendered, "variable_choices": choices}
    eval_fn(f"window.onPreviewResult({json.dumps(result)})")


def _handle_prompt_reset_defaults(eval_fn: Callable[[str], None]) -> None:
    """Return the shipped default template and variables via window.onDefaultsLoaded."""
    from aqt import mw

    try:
        addon = mw.addonManager.addonFromModule(__name__)
        defaults: dict[str, Any] = mw.addonManager.addonConfigDefaults(addon) or {}
    except Exception:
        defaults = {}

    template: str = defaults.get("llm", {}).get("prompt_template", "")
    variables: list[dict[str, Any]] = defaults.get("prompt_variables", [])
    payload = {"template": template, "variables": variables}
    eval_fn(f"window.onDefaultsLoaded({json.dumps(payload)})")
