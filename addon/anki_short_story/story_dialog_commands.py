"""Story dialog command dispatcher — handles all pycmd() commands from the story UI.

JavaScript in the story generator webview sends commands via pycmd(). This
module is the single dispatch point for those commands (generate, tweak,
refresh, TTS, browser, settings). It is classified as a UI layer module
because it opens SettingsDialog and the Anki Browser directly.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import threading
import uuid
from collections.abc import Callable
from typing import Any, cast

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


def _dispatch_generate_story(
    cmd: str,
    eval_fn: Callable[[str], None],
    deck_id: int | None,
) -> None:
    """Dispatch generate_story command."""
    _, card_ids_obj = _parse_json_command(cmd, "generate_story:")
    card_ids = _validate_card_ids(card_ids_obj)
    logger.info("Bridge received generate_story, card_ids (%d): %s", len(card_ids) if card_ids else 0, card_ids)
    _handle_generate(card_ids, eval_fn, deck_id)


def _dispatch_tweak_story(cmd: str, eval_fn: Callable[[str], None]) -> None:
    """Dispatch tweak_story command."""
    _, payload = _parse_json_command(cmd, "tweak_story:")
    if payload and isinstance(payload, dict):
        _handle_tweak(payload, eval_fn)


def _dispatch_refresh_cards(
    cmd: str,
    eval_fn: Callable[[str], None],
    deck_id: int | None,
) -> None:
    """Dispatch refresh_cards command."""
    _, payload = _parse_json_command(cmd, "refresh_cards:")
    if payload and isinstance(payload, dict):
        _handle_refresh_cards(payload, eval_fn, deck_id)


def _dispatch_regenerate_hobo_prompt(
    cmd: str,
    eval_fn: Callable[[str], None],
) -> None:
    """Dispatch regenerate_hobo_prompt command."""
    _, card_ids_obj = _parse_json_command(cmd, "regenerate_hobo_prompt:")
    card_ids = _validate_card_ids(card_ids_obj)
    if card_ids:
        _handle_regenerate_hobo_prompt(card_ids, eval_fn)


def _dispatch_open_browser(cmd: str) -> None:
    """Dispatch open_browser command."""
    try:
        card_id = int(cmd[len("open_browser:"):])
        open_browser(card_id)
    except ValueError:
        pass


def _validate_card_ids(card_ids_obj: object | None) -> list[int] | None:
    """Validate and cast card_ids object to list[int] or None."""
    if card_ids_obj is None:
        return None
    if isinstance(card_ids_obj, list):
        return cast(list[int], card_ids_obj)
    return None


def handle_story_command(
    cmd: str,
    eval_fn: Callable[[str], None],
    deck_id: int | None = None,
) -> bool:
    """Parse a story dialog pycmd command and dispatch to the appropriate handler.

    Args:
        cmd: The raw command string from pycmd().
        eval_fn: Callable to evaluate JavaScript in the webview
                 (e.g. self.webview.eval).
        deck_id: Current deck ID, needed for story generation.

    Returns:
        True if the command was handled, False otherwise.
    """
    if cmd.startswith("generate_story:"):
        _dispatch_generate_story(cmd, eval_fn, deck_id)
        return True

    if cmd.startswith("tweak_story:"):
        _dispatch_tweak_story(cmd, eval_fn)
        return True

    if cmd.startswith("refresh_cards:"):
        _dispatch_refresh_cards(cmd, eval_fn, deck_id)
        return True

    if cmd.startswith("regenerate_hobo_prompt:"):
        _dispatch_regenerate_hobo_prompt(cmd, eval_fn)
        return True

    if cmd.startswith("open_browser:"):
        _dispatch_open_browser(cmd)
        return True

    if cmd == "open_settings":
        _handle_open_settings()
        return True

    if cmd == "toggle_view_mode":
        _handle_toggle_view_mode(eval_fn, deck_id)
        return True

    # Svelte bridge: async_cmd + frontend_log
    if cmd.startswith("async_cmd:"):
        _handle_async_cmd(cmd[len("async_cmd:"):], eval_fn, deck_id)
        return True

    if cmd.startswith("frontend_log:"):
        _handle_frontend_log(cmd[len("frontend_log:"):])
        return True

    return _dispatch_tts_command(cmd, eval_fn)


def _dispatch_tts_command(cmd: str, eval_fn: Callable[[str], None]) -> bool:
    """Handle TTS-related bridge commands."""
    if cmd.startswith("tts_play:"):
        _, text = _parse_json_command(cmd, "tts_play:")
        if text and isinstance(text, str):
            _handle_tts_play(text, eval_fn)
        return True

    if cmd.startswith("tts_download:"):
        file_path = cmd[len("tts_download:"):]
        logger.debug("Bridge received tts_download: %s", file_path)
        _handle_tts_download(file_path, eval_fn)
        return True

    return False


def open_browser(card_id: int) -> None:
    """Open the Anki card browser filtered to a specific card."""
    logger.debug("open_browser: card_id=%d", card_id)
    from aqt import mw
    from aqt.browser import Browser

    browser = Browser(mw, search=(f"cid:{card_id}",))
    browser.show()


def _handle_toggle_view_mode(
    eval_fn: Callable[[str], None],
    deck_id: int | None,
) -> None:
    """Toggle card_view_mode between compact and detailed, save to config, reload UI."""
    from aqt import mw

    addon_id = mw.addonManager.addonFromModule(__name__)
    config = mw.addonManager.getConfig(addon_id) or {}

    current = config.get("card_view_mode", "compact")
    new_mode = "detailed" if current == "compact" else "compact"
    config["card_view_mode"] = new_mode
    mw.addonManager.writeConfig(addon_id, config)
    logger.info("Toggled card_view_mode: %s -> %s", current, new_mode)

    # Swap view client-side — preserves strategy/days_back/suspended selections
    eval_fn(f"window._swapViewMode('{new_mode}');")


def _handle_open_settings() -> None:
    """Open the add-on settings dialog."""
    logger.debug("Opening settings dialog")
    from aqt import mw

    from .settings import SettingsDialog

    dialog = SettingsDialog(mw)
    dialog.exec()


def _handle_generate(
    card_ids: list[int] | None,
    eval_fn: Callable[[str], None],
    deck_id: int | None,
) -> None:
    """Generate a story in a background thread and update the UI via eval_fn.

    Args:
        card_ids: Card IDs to include, or None for all.
        eval_fn: JS eval callback for UI updates.
        deck_id: Current deck ID.
    """
    logger.debug("_handle_generate called with card_ids: %s", card_ids)

    from aqt import mw

    from .story_service import generate_story, get_card_data_by_ids

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

    def _do_call():
        logger.debug("Starting LLM call in background thread")
        # Fetch card data by IDs directly — avoids re-querying with a
        # potentially different strategy than what the user selected.
        fetched_card_data = None
        if card_ids is not None:
            fetched_card_data = get_card_data_by_ids(mw.col, config, card_ids)
        story, prompt, error, truncated = generate_story(
            mw.col, config, deck_id=deck_id, card_data=fetched_card_data,
        )
        logger.debug("generate_story completed, story=%s, error=%s, truncated=%s",
                      story is not None, error, truncated)

        def _update_ui():
            if error:
                eval_fn(
                    f"document.getElementById('story-status').innerText = {json.dumps('Error: ' + error)};"
                    "onStoryComplete(false);"
                )
            elif story:
                # No HTML escaping - LLM output is trusted to include clickable spans
                result_story = story
                if truncated:
                    result_story += (
                        '<p style="color:#b58900;font-style:italic;margin-top:1em">'
                        '⚠ Story was cut short by the token limit. '
                        'Increase "Max tokens" in Settings → AI tab.</p>'
                    )
                messages = [
                    {"role": "user", "content": prompt or ""},
                    {"role": "assistant", "content": story}
                ]
                messages_json = json.dumps(messages)

                eval_fn(
                    f"document.getElementById('story-status').innerText = ''; "
                    f"document.getElementById('story-result').innerHTML = {json.dumps(result_story)}; "
                    f"window.storyConversation = {messages_json};"
                    f"onStoryComplete(true);"
                )

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_call, daemon=True).start()


def _handle_tweak(
    payload: dict,
    eval_fn: Callable[[str], None],
) -> None:
    """Refine an existing story using conversation history.

    Args:
        payload: Dict with 'conversation' (message list) and 'tweak_prompt' (string).
        eval_fn: JS eval callback for UI updates.
    """
    from aqt import mw

    from .story_service import refine_story

    conversation = payload.get("conversation", [])
    tweak_prompt = payload.get("tweak_prompt", "")

    if not conversation or not tweak_prompt:
        logger.debug("_handle_tweak: missing conversation or tweak_prompt")
        return

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

    def _do_call():
        story, updated_conversation, error, truncated = refine_story(config, conversation, tweak_prompt)

        def _update_ui():
            if error:
                eval_fn(
                    f"document.getElementById('story-status').innerText = {json.dumps('Error: ' + error)};"
                    "onStoryComplete(false);"
                )
            elif story:
                # No HTML escaping - LLM output is trusted to include clickable spans
                result_story = story
                if truncated:
                    result_story += (
                        '<p style="color:#b58900;font-style:italic;margin-top:1em">'
                        '⚠ Story was cut short by the token limit. '
                        'Increase "Max tokens" in Settings → AI tab.</p>'
                    )
                messages_json = json.dumps(updated_conversation)

                eval_fn(
                    f"document.getElementById('story-status').innerText = ''; "
                    f"document.getElementById('story-result').innerHTML = {json.dumps(result_story)}; "
                    f"window.storyConversation = {messages_json};"
                    f"onStoryComplete(true);"
                )

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_call, daemon=True).start()


def _handle_refresh_cards(
    payload: dict,
    eval_fn: Callable[[str], None],
    deck_id: int | None,
) -> None:
    """Refresh card list based on strategy/days_back/suspended controls.

    Args:
        payload: Dict with 'strategy', 'days_back', 'suspended' keys.
        eval_fn: JS eval callback for UI updates.
        deck_id: Current deck ID.
    """
    from aqt import mw

    from .story_service import get_cards_for_story_with_strategy

    strategy = payload.get("strategy", "most_fails")
    days_back = payload.get("days_back", 0)
    suspended = payload.get("suspended", "exclude")
    limit = payload.get("limit")  # None → service uses config default

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

    def _do_refresh():
        cards, _unmapped = get_cards_for_story_with_strategy(
            mw.col, config,
            strategy=strategy,
            days_back=days_back,
            suspended=suspended,
            limit=limit,
            deck_id=deck_id,
        )
        cards_json = json.dumps(cards)

        def _update_ui():
            eval_fn(f"window.onCardsRefreshed({cards_json});")

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_refresh, daemon=True).start()


def _handle_regenerate_hobo_prompt(
    card_ids: list[int],
    eval_fn: Callable[[str], None],
) -> None:
    """Regenerate Hobo Mode prompt for the given card IDs.

    Args:
        card_ids: List of card IDs to include in the prompt.
        eval_fn: JS eval callback for UI updates.
    """
    from aqt import mw

    from .story_service import DEFAULT_PROMPT, get_card_data_by_ids, render_story_prompt

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

    def _do_regenerate():
        # Get card data for the given IDs
        cards = get_card_data_by_ids(mw.col, config, card_ids)

        # Get prompt template
        template_str = config.get("llm", {}).get("prompt_template", "")
        if not template_str:
            template_str = DEFAULT_PROMPT

        # Render prompt
        rendered_prompt = render_story_prompt(cards, template_str)

        if not rendered_prompt:
            rendered_prompt = (
                "Error: Invalid prompt template. Please check your settings.\n\n"
                "Your template has syntax errors or uses undefined variables."
            )

        # Escape for JavaScript
        prompt_escaped = json.dumps(rendered_prompt)

        def _update_ui():
            eval_fn(f"window.onHoboPromptRegenerated({prompt_escaped});")

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_regenerate, daemon=True).start()


# ---------------------------------------------------------------------------
# TTS bridge commands
# ---------------------------------------------------------------------------


def _get_tts_temp_dir() -> str:
    """Return the TTS temp directory path, creating it if necessary."""
    from aqt import mw

    temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
    os.makedirs(temp_dir, exist_ok=True)
    return temp_dir


def _handle_tts_play(
    text: str,
    eval_fn: Callable[[str], None],
) -> None:
    """Generate TTS audio in a background thread and send to webview.

    Args:
        text: The story text to convert to speech.
        eval_fn: JS eval callback for UI updates.
    """
    from aqt import mw

    from .tts import (
        cleanup_tts_files,
        generate_speech,
        get_audio_mime_type,
        save_tts_audio,
    )

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}
    tts_config = config.get("tts", {})

    def _do_tts_call():
        audio_bytes, error = generate_speech(text, tts_config)

        def _update_tts_ui():
            if error or audio_bytes is None:
                safe_error = error or "No audio data received"
                eval_fn(f"onTTSError({json.dumps(safe_error)});")
                return

            provider = tts_config.get("provider", "")
            is_wav = provider == "gemini"
            mime_type = get_audio_mime_type(provider)

            # Get voice name for filename
            provider_config = tts_config.get(provider, {})
            if provider == "elevenlabs":
                voice_name = provider_config.get("voice_name", "voice")
            else:
                voice_name = provider_config.get("voice", "voice")

            # Clean up old files before saving new one
            temp_dir = _get_tts_temp_dir()
            cleanup_tts_files(temp_dir)

            file_path = save_tts_audio(audio_bytes, temp_dir, voice_name, is_wav=is_wav)
            b64_audio = base64.b64encode(audio_bytes).decode("ascii")

            eval_fn(
                f"onTTSReady({json.dumps(b64_audio)}, {json.dumps(mime_type)}, {json.dumps(file_path)});"
            )

        mw.taskman.run_on_main(_update_tts_ui)

    threading.Thread(target=_do_tts_call, daemon=True).start()


def _handle_tts_download(
    file_path: str,
    eval_fn: Callable[[str], None],
) -> None:
    """Open a file save dialog and copy the TTS audio file."""
    import shutil

    from aqt import mw
    from aqt.qt import QFileDialog

    if not os.path.isfile(file_path):
        eval_fn("onTTSError('Audio file not found.');")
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
            logger.debug("Failed to save TTS audio: %s", e)
            eval_fn(f"onTTSError({json.dumps('Save failed: ' + str(e))});")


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
    if truncated:
        result_story += (
            '<p style="color:#b58900;font-style:italic;margin-top:1em">'
            '\u26a0 Story was cut short by the token limit. '
            'Increase "Max tokens" in Settings \u2192 AI tab.</p>'
        )

    conversation = [
        {"role": "user", "content": prompt or ""},
        {"role": "assistant", "content": story or ""},
    ]

    progress_fn(100, "Done")
    return {"story": result_story, "conversation": conversation, "truncated": truncated}


def _op_tweak_story(
    payload: dict[str, Any],
    progress_fn: Callable[[int, str], None],
    deck_id: int | None,
) -> dict[str, Any]:
    """Refine an existing story with a tweak prompt."""
    from aqt import mw

    from .story_service import refine_story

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
    if truncated:
        result_story += (
            '<p style="color:#b58900;font-style:italic;margin-top:1em">'
            '\u26a0 Story was cut short by the token limit. '
            'Increase "Max tokens" in Settings \u2192 AI tab.</p>'
        )

    progress_fn(100, "Done")
    return {"story": result_story, "conversation": updated_conversation, "truncated": truncated}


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
    from .story_service import DEFAULT_PROMPT, get_card_data_by_ids, render_story_prompt

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}
    card_ids = payload.get("card_ids", [])

    progress_fn(10, "Regenerating prompt...")
    cards = get_card_data_by_ids(mw.col, config, card_ids)

    template_str = config.get("llm", {}).get("prompt_template", "")
    if not template_str:
        template_str = DEFAULT_PROMPT

    rendered_prompt = render_story_prompt(cards, template_str)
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
