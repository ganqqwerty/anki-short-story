"""Story dialog command dispatcher — handles all pycmd() commands from the story UI.

The Svelte story UI sends commands via pycmd(). This module is the single
dispatch point for those commands. It is classified as a UI layer module
because it opens SettingsDialog and the Anki Browser directly.

Commands:
  - open_browser:<card_id>   — open Anki card browser
  - open_settings            — open add-on settings dialog
  - toggle_view_mode         — flip compact/detailed and persist
  - tts_download:<path>      — save TTS audio file
  - async_cmd:<json>         — async operation (generate, tweak, refresh, etc.)
  - frontend_log:<json>      — frontend log message
"""

from __future__ import annotations

import base64
import json
import logging
import os
import threading
import uuid
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


def _parse_json_command(cmd: str, prefix: str) -> tuple[str, object | None]:
    """Extract and parse JSON payload from a prefixed bridge command.

    Returns:
        (raw_payload, parsed) — parsed is None on decode error.
    """
    raw = cmd[len(prefix):]
    try:
        return raw, json.loads(raw)
    except json.JSONDecodeError as e:
        logger.debug("JSON decode error for %s: %s", prefix.rstrip(":"), e)
        return raw, None


def _dispatch_open_browser(cmd: str) -> None:
    """Dispatch open_browser command."""
    try:
        card_id = int(cmd[len("open_browser:"):])
        open_browser(card_id)
    except ValueError:
        pass


def handle_story_command(
    cmd: str,
    eval_fn: Callable[[str], None],
    deck_id: int | None = None,
    on_settings_closed: Callable[[], None] | None = None,
) -> bool:
    """Parse a story dialog pycmd command and dispatch to the appropriate handler.

    Args:
        cmd: The raw command string from pycmd().
        eval_fn: Callable to evaluate JavaScript in the webview
                 (e.g. self.webview.eval).
        deck_id: Current deck ID, needed for story generation.
        on_settings_closed: Optional callback invoked after the settings
            dialog closes (save or cancel), used to reload the story UI.

    Returns:
        True if the command was handled, False otherwise.
    """
    if cmd.startswith("open_browser:"):
        _dispatch_open_browser(cmd)
        return True

    if cmd == "open_settings":
        _handle_open_settings(on_settings_closed)
        return True

    if cmd == "toggle_view_mode":
        _handle_toggle_view_mode()
        return True

    # Svelte bridge: async_cmd + frontend_log
    if cmd.startswith("async_cmd:"):
        _handle_async_cmd(cmd[len("async_cmd:"):], eval_fn, deck_id)
        return True

    if cmd.startswith("frontend_log:"):
        _handle_frontend_log(cmd[len("frontend_log:"):])
        return True

    if cmd.startswith("tts_download:"):
        file_path = cmd[len("tts_download:"):]
        logger.debug("Bridge received tts_download: %s", file_path)
        _handle_tts_download(file_path)
        return True

    return False


def open_browser(card_id: int) -> None:
    """Open the Anki card browser filtered to a specific card."""
    logger.debug("open_browser: card_id=%d", card_id)
    from aqt import mw
    from aqt.browser import Browser

    browser = Browser(mw, search=(f"cid:{card_id}",))
    browser.show()


def _handle_toggle_view_mode() -> None:
    """Toggle card_view_mode between compact and detailed, save to config."""
    from aqt import mw

    addon_id = mw.addonManager.addonFromModule(__name__)
    config = mw.addonManager.getConfig(addon_id) or {}

    current = config.get("card_view_mode", "compact")
    new_mode = "detailed" if current == "compact" else "compact"
    config["card_view_mode"] = new_mode
    mw.addonManager.writeConfig(addon_id, config)
    logger.info("Toggled card_view_mode: %s -> %s", current, new_mode)


def _handle_open_settings(
    on_settings_closed: Callable[[], None] | None = None,
) -> None:
    """Open the add-on settings dialog, then reload the story UI.

    Deferred to the next event loop tick because this is called from a
    webview bridge callback — calling exec() directly from a bridge
    handler prevents the new webview from loading its HTML.

    After the settings dialog closes (save or cancel), *on_settings_closed*
    is invoked so config changes take effect immediately.
    """
    logger.debug("Opening settings dialog")
    from aqt import mw
    from aqt.qt import QTimer

    def _open() -> None:
        from .settings import SettingsDialog

        dialog = SettingsDialog(mw)
        dialog.exec()

        if on_settings_closed is not None:
            logger.debug("Reloading story dialog after settings change")
            on_settings_closed()

    QTimer.singleShot(0, _open)


# ---------------------------------------------------------------------------
# TTS download (synchronous — runs on main thread)
# ---------------------------------------------------------------------------


def _get_tts_temp_dir() -> str:
    """Return the TTS temp directory path, creating it if necessary."""
    from aqt import mw

    temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
    os.makedirs(temp_dir, exist_ok=True)
    return temp_dir


def _handle_tts_download(file_path: str) -> None:
    """Open a file save dialog and copy the TTS audio file."""
    import shutil

    from aqt import mw
    from aqt.qt import QFileDialog

    if not os.path.isfile(file_path):
        logger.warning("TTS download: audio file not found: %s", file_path)
        return

    ext = os.path.splitext(file_path)[1]
    default_name = f"story{ext}"

    save_path, _ = QFileDialog.getSaveFileName(
        mw,
        "Save Audio",
        default_name,
        f"Audio files (*{ext})",
    )
    if save_path:
        try:
            shutil.copy2(file_path, save_path)
            logger.debug("TTS audio saved to %s", save_path)
        except OSError as e:
            logger.warning("Failed to save TTS audio: %s", e)


# ---------------------------------------------------------------------------
# Svelte async command dispatcher (same pattern as settings/commands.py)
# ---------------------------------------------------------------------------

def _handle_async_cmd(
    payload_str: str,
    eval_fn: Callable[[str], None],
    deck_id: int | None,
) -> None:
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
        mw.taskman.run_on_main(lambda: eval_fn(js))

    def _progress(pct: int, message: str) -> None:
        data = json.dumps({"id": job_id, "progress": pct, "message": message})
        _main_eval(f"window.onAsyncProgress({data})")

    def _run() -> None:
        try:
            result = _dispatch_async_op(op, op_payload, _progress, deck_id)
            data = json.dumps({"id": job_id, "ok": True, "result": result})
            _main_eval(f"window.onAsyncDone({data})")
        except Exception as exc:
            logger.exception("async_cmd %s failed", op)
            data = json.dumps({"id": job_id, "ok": False, "error": str(exc)})
            _main_eval(f"window.onAsyncDone({data})")

    threading.Thread(target=_run, daemon=True).start()


def _op_generate_story(
    payload: dict[str, Any],
    progress_fn: Callable[[int, str], None],
    deck_id: int | None,
) -> dict[str, Any]:
    """Generate a story and return the result dict."""
    from aqt import mw

    from .story_service import generate_story, get_card_data_by_ids

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}
    card_ids = payload.get("card_ids")

    progress_fn(10, "Preparing cards...")

    fetched_card_data = None
    if card_ids is not None:
        fetched_card_data = get_card_data_by_ids(mw.col, config, card_ids)

    progress_fn(30, "Generating story...")
    story, prompt, error, truncated = generate_story(
        mw.col, config, deck_id=deck_id, card_data=fetched_card_data,
    )

    if error:
        raise RuntimeError(error)

    result_story = story or ""
    logger.info(
        "_op_generate_story: annotated_mode=%s truncated=%s story_length=%d",
        bool(config.get("annotated_mode")),
        truncated,
        len(result_story),
    )
    if truncated:
        result_story += (
            '<p style="color:#b58900;font-style:italic;margin-top:1em">'
            '\u26a0 Story was cut short by the token limit. '
            'Increase "Max tokens" in Settings \u2192 AI tab.</p>'
        )

    conversation_user_message: dict[str, Any] = {"role": "user", "content": prompt or ""}
    if config.get("annotated_mode"):
        conversation_user_message["visible_cards"] = [
            {
                "card_id": card["card_id"],
                "word": card.get("word", ""),
                "definition": card.get("definition", ""),
                "sentence": card.get("sentence", ""),
            }
            for card in (fetched_card_data or [])
        ]

    conversation = [
        conversation_user_message,
        {"role": "assistant", "content": story or ""},
    ]

    progress_fn(100, "Done")
    result: dict[str, Any] = {"story": result_story, "conversation": conversation, "truncated": truncated}

    from .story_service import (
        get_last_card_map,
        get_last_raw_llm_answer,
        get_last_story_data,
        get_last_visible_cards,
    )

    story_data = get_last_story_data()
    if story_data is not None:
        visible_cards = get_last_visible_cards()
        if visible_cards is not None:
            conversation[0]["visible_cards"] = visible_cards
        result["story_data"] = story_data
        result["story_text"] = story or ""
        result["annotated"] = True
        card_map = get_last_card_map()
        if card_map is not None:
            result["card_map"] = card_map
    raw_llm_answer = get_last_raw_llm_answer()
    if raw_llm_answer is not None:
        result["raw_llm_answer"] = raw_llm_answer

    return result


def _op_tweak_story(
    payload: dict[str, Any],
    progress_fn: Callable[[int, str], None],
    deck_id: int | None,
) -> dict[str, Any]:
    """Refine an existing story with a tweak prompt."""
    from aqt import mw

    from .story_service import (
        get_last_card_map,
        get_last_raw_llm_answer,
        get_last_story_data,
        refine_story,
    )

    conversation = payload.get("conversation", [])
    tweak_prompt = payload.get("tweak_prompt", "")

    if not conversation or not tweak_prompt:
        raise ValueError("Missing conversation or tweak_prompt")

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

    progress_fn(10, "Refining story...")
    story, updated_conversation, error, truncated = refine_story(
        config, conversation, tweak_prompt,
    )

    if error:
        raise RuntimeError(error)

    result_story = story or ""
    logger.info(
        "_op_tweak_story: annotated_mode=%s truncated=%s story_length=%d",
        bool(config.get("annotated_mode")),
        truncated,
        len(result_story),
    )
    if truncated:
        result_story += (
            '<p style="color:#b58900;font-style:italic;margin-top:1em">'
            '\u26a0 Story was cut short by the token limit. '
            'Increase "Max tokens" in Settings \u2192 AI tab.</p>'
        )

    progress_fn(100, "Done")
    result: dict[str, Any] = {"story": result_story, "conversation": updated_conversation, "truncated": truncated}

    story_data = get_last_story_data()
    if story_data is not None:
        result["story_data"] = story_data
        result["story_text"] = story or ""
        result["annotated"] = True
        card_map = get_last_card_map()
        if card_map is not None:
            result["card_map"] = card_map
    raw_llm_answer = get_last_raw_llm_answer()
    if raw_llm_answer is not None:
        result["raw_llm_answer"] = raw_llm_answer

    return result


def _op_refresh_cards(
    payload: dict[str, Any],
    progress_fn: Callable[[int, str], None],
    deck_id: int | None,
) -> dict[str, Any]:
    """Refresh card list based on filter changes."""
    from aqt import mw

    from .story_service import get_cards_for_story_with_strategy

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

    strategy = payload.get("strategy", "most_fails")
    days_back = payload.get("days_back", 0)
    suspended = payload.get("suspended", "exclude")
    limit = payload.get("limit")

    progress_fn(10, "Fetching cards...")
    cards, _unmapped = get_cards_for_story_with_strategy(
        mw.col, config,
        strategy=strategy,
        days_back=days_back,
        suspended=suspended,
        limit=limit,
        deck_id=deck_id,
    )

    progress_fn(100, "Done")
    return {"cards": cards}


def _op_regenerate_hobo_prompt(
    payload: dict[str, Any],
    progress_fn: Callable[[int, str], None],
    deck_id: int | None,
) -> dict[str, Any]:
    """Regenerate the Hobo Mode prompt for given card IDs."""
    from aqt import mw

    from . import hobo_mode
    from .story_service import (
        DEFAULT_PROMPT,
        get_card_data_by_ids,
        get_language_settings_error,
        render_story_prompt,
    )

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}
    card_ids = payload.get("card_ids", [])

    progress_fn(10, "Regenerating prompt...")
    cards = get_card_data_by_ids(mw.col, config, card_ids)

    language_error = get_language_settings_error(config)
    if language_error is not None:
        progress_fn(100, "Done")
        return {
            "prompt": f"{language_error}\n\nOpen Settings -> Prompt to fill in both language fields.",
            "provider_urls": [],
            "prompt_too_long": False,
            "prompt_length": 0,
        }

    template_str = config.get("llm", {}).get("prompt_template", "")
    if not template_str:
        template_str = DEFAULT_PROMPT

    rendered_prompt = render_story_prompt(cards, template_str, config=config)
    if not rendered_prompt:
        rendered_prompt = (
            "Error: Invalid prompt template. Please check your settings.\n\n"
            "Your template has syntax errors or uses undefined variables."
        )

    provider_urls = [
        {
            "name": p.name,
            "url": p.url,
            "supports_prefill": p.supports_prefill,
            "prefilled_url": p.prefilled_url,
        }
        for p in hobo_mode.generate_provider_urls(rendered_prompt)
    ]
    prompt_too_long, prompt_length = hobo_mode.is_prompt_too_long(rendered_prompt)

    progress_fn(100, "Done")
    return {
        "prompt": rendered_prompt,
        "provider_urls": provider_urls,
        "prompt_too_long": prompt_too_long,
        "prompt_length": prompt_length,
    }


def _op_tts_play(
    payload: dict[str, Any],
    progress_fn: Callable[[int, str], None],
    deck_id: int | None,
) -> dict[str, Any]:
    """Generate TTS audio and return base64 data."""
    from aqt import mw

    from .tts import (
        cleanup_tts_files,
        generate_speech,
        get_audio_mime_type,
        save_tts_audio,
    )

    text = payload.get("text", "")
    if not text:
        raise ValueError("No text provided for TTS")

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}
    tts_config = config.get("tts", {})

    progress_fn(10, "Generating audio...")
    audio_bytes, error = generate_speech(text, tts_config)

    if error or audio_bytes is None:
        raise RuntimeError(error or "No audio data received")

    provider = tts_config.get("provider", "")
    is_wav = provider == "gemini"
    mime_type = get_audio_mime_type(provider)

    provider_config = tts_config.get(provider, {})
    if provider == "elevenlabs":
        voice_name = provider_config.get("voice_name", "voice")
    else:
        voice_name = provider_config.get("voice", "voice")

    temp_dir = _get_tts_temp_dir()
    cleanup_tts_files(temp_dir)
    file_path = save_tts_audio(audio_bytes, temp_dir, voice_name, is_wav=is_wav)
    b64_audio = base64.b64encode(audio_bytes).decode("ascii")

    progress_fn(100, "Done")
    return {"audio_base64": b64_audio, "mime_type": mime_type, "file_path": file_path}


_OP_HANDLERS: dict[str, Callable[..., Any]] = {
    "generate_story": _op_generate_story,
    "tweak_story": _op_tweak_story,
    "refresh_cards": _op_refresh_cards,
    "regenerate_hobo_prompt": _op_regenerate_hobo_prompt,
    "tts_play": _op_tts_play,
}


def _dispatch_async_op(
    op: str,
    payload: dict[str, Any],
    progress_fn: Callable[[int, str], None],
    deck_id: int | None,
) -> Any:
    """Dispatch to the appropriate handler."""
    handler = _OP_HANDLERS.get(op)
    if handler is None:
        raise ValueError(f"Unknown async op: {op!r}")
    return handler(payload, progress_fn, deck_id)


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
