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

_SIMPLE_COMMANDS: dict[str, Callable[..., None]] = {
    "settings_cancel": lambda eval_fn, dialog: dialog.reject(),
    "settings_reset_defaults": lambda eval_fn, dialog: _handle_reset_defaults(dialog),
    "prompt_reset_defaults": lambda eval_fn, dialog: _handle_prompt_reset_defaults(eval_fn),
}

_PREFIX_COMMANDS: list[tuple[str, Callable[..., None]]] = [
    ("settings_save:", lambda payload, eval_fn, dialog: _handle_settings_save(payload, eval_fn, dialog)),
    ("async_cmd:", lambda payload, eval_fn, dialog: _handle_async_cmd(payload, eval_fn)),
    ("frontend_log:", lambda payload, eval_fn, dialog: _handle_frontend_log(payload)),
    ("prompt_save_state:", lambda payload, eval_fn, dialog: _handle_prompt_save_state(payload, eval_fn)),
    ("prompt_validate:", lambda payload, eval_fn, dialog: _handle_prompt_validate(payload, eval_fn)),
    ("prompt_preview:", lambda payload, eval_fn, dialog: _handle_prompt_preview(payload, eval_fn)),
    ("prompt_js_error:", lambda payload, eval_fn, dialog: logger.error("prompt_js_error: %s", payload)),
]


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
    handler = _SIMPLE_COMMANDS.get(cmd)
    if handler is not None:
        handler(eval_fn, dialog)
        return True
    for prefix, prefix_handler in _PREFIX_COMMANDS:
        if cmd.startswith(prefix):
            prefix_handler(cmd[len(prefix):], eval_fn, dialog)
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


def _op_test_api(payload: dict[str, Any], progress_fn: Callable[[int, str], None]) -> Any:
    from ..story_service import test_api_connection
    llm_cfg: dict[str, Any] = {
        "provider": payload.get("provider", ""),
        "api_key": payload.get("api_key", ""),
        "model": payload.get("model", ""),
    }
    if "base_url" in payload:
        llm_cfg["base_url"] = payload["base_url"]
    progress_fn(10, "Connecting…")
    response = test_api_connection(llm_cfg)
    progress_fn(100, "Done")
    if response is None:
        raise RuntimeError("API connection failed — check your API key and model settings.")
    return {"response": response}


def _op_fetch_voices(payload: dict[str, Any], progress_fn: Callable[[int, str], None]) -> Any:
    from ..tts import list_voices
    provider = payload.get("provider", "")
    api_key = payload.get("api_key", "")
    progress_fn(10, "Fetching voices…")
    voices, error = list_voices(provider, {"api_key": api_key})
    progress_fn(100, "Done")
    if error:
        raise RuntimeError(error)
    return voices


def _op_test_voice(payload: dict[str, Any], progress_fn: Callable[[int, str], None]) -> Any:
    import os

    from aqt import mw
    from aqt.sound import av_player

    from ..tts import generate_speech, save_tts_audio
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


def _op_auto_map_field(payload: dict[str, Any], progress_fn: Callable[[int, str], None]) -> Any:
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


def _op_suggest_tweak(payload: dict[str, Any], progress_fn: Callable[[int, str], None]) -> Any:
    from ..prompt_enhancer import suggest_tweak
    existing_labels: list[str] = payload.get("existing_labels", [])
    llm_config: dict[str, Any] = payload.get("llm_config", {})
    progress_fn(10, "Thinking…")
    label, tweak_prompt, error = suggest_tweak(existing_labels, llm_config)
    progress_fn(100, "Done")
    if error:
        raise RuntimeError(error)
    return {"label": label, "prompt": tweak_prompt}


def _op_open_log_folder(payload: dict[str, Any], progress_fn: Callable[[int, str], None]) -> Any:
    import subprocess
    addon_dir: str = payload.get("addon_dir", "")
    if addon_dir:
        subprocess.Popen(["open", addon_dir])
    return {}


_OP_HANDLERS: dict[str, Callable[..., Any]] = {
    "test_api": _op_test_api,
    "fetch_voices": _op_fetch_voices,
    "test_voice": _op_test_voice,
    "auto_map_field": _op_auto_map_field,
    "suggest_tweak": _op_suggest_tweak,
    "open_log_folder": _op_open_log_folder,
}


def _dispatch_op(
    op: str,
    payload: dict[str, Any],
    progress_fn: Callable[[int, str], None],
) -> Any:
    """Dispatch to the appropriate PURE layer function."""
    handler = _OP_HANDLERS.get(op)
    if handler is None:
        raise ValueError(f"Unknown async op: {op!r}")
    return handler(payload, progress_fn)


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
        if name.lower() in {"card", "cards", "cards_block"}:
            error_payload = {"error": f'Variable name "{name}" is reserved.'}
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
    annotated_mode = bool(payload.get("annotated_mode", False))

    validation = validate_template(
        template_str,
        prompt_variable_names=variable_names,
        annotated_mode=annotated_mode,
    )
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
    from ..story_service import render_prompt_preview

    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        result: dict[str, Any] = {"error": "Invalid JSON payload", "prompt_text": None}
        eval_fn(f"window.onPreviewResult({json.dumps(result)})")
        return

    template_str: str = payload.get("template", "")
    variables: list[dict[str, Any]] = payload.get("variables", [])
    preview_config = {
        "prompt_variables": variables,
        "annotated_mode": bool(payload.get("annotated_mode", False)),
        "target_language": payload.get("target_language", ""),
        "translation_language": payload.get("translation_language", ""),
        "llm": {
            "prompt_card_fields": payload.get("prompt_card_fields", []),
        },
    }

    rendered, choices = render_prompt_preview(template_str, preview_config)
    if rendered is None:
        result = {"error": "Invalid template — could not render.", "prompt_text": None}
    else:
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
    card_fields: list[str] = defaults.get("llm", {}).get("prompt_card_fields", [])
    payload = {"template": template, "variables": variables, "card_fields": card_fields}
    eval_fn(f"window.onDefaultsLoaded({json.dumps(payload)})")
