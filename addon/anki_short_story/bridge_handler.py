"""Shared bridge command handling for JavaScript-Python communication.

Both the congrats page and the reviewer dialog use pycmd() to send commands
from JavaScript to Python. The command format and handling logic is identical;
the only difference is the eval target (mw.web.eval vs self.webview.eval).

This module provides that shared logic, parameterised by an eval_fn callback.
"""

import base64
import html as html_module
import json
import logging
import os
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)


def dispatch_bridge_command(
    cmd: str,
    eval_fn: Callable[[str], None],
    deck_id: int | None = None,
) -> bool:
    """Parse a bridge command and dispatch to the appropriate handler.

    Args:
        cmd: The raw command string from pycmd().
        eval_fn: Callable to evaluate JavaScript in the webview
                 (e.g. mw.web.eval or self.webview.eval).
        deck_id: Current deck ID, needed for story generation.

    Returns:
        True if the command was handled, False otherwise.
    """
    if cmd.startswith("generate_story:"):
        card_ids_json = cmd[len("generate_story:"):]
        logger.debug("Bridge received generate_story, raw JSON: %s", card_ids_json)
        try:
            card_ids = json.loads(card_ids_json)
            logger.debug("Parsed card_ids: %s, types: %s", card_ids, [type(x) for x in card_ids])
        except json.JSONDecodeError as e:
            logger.debug("JSON decode error: %s", e)
            card_ids = None
        _handle_generate(card_ids, eval_fn, deck_id)
        return True

    if cmd.startswith("tweak_story:"):
        payload_json = cmd[len("tweak_story:"):]
        logger.debug("Bridge received tweak_story, raw JSON: %s", payload_json)
        try:
            payload = json.loads(payload_json)
            _handle_tweak(payload, eval_fn)
        except json.JSONDecodeError as e:
            logger.debug("JSON decode error for tweak_story: %s", e)
        return True

    if cmd.startswith("open_browser:"):
        try:
            card_id = int(cmd[len("open_browser:"):])
            open_browser(card_id)
        except ValueError:
            pass
        return True

    if cmd.startswith("tts_play:"):
        text_json = cmd[len("tts_play:"):]
        logger.debug("Bridge received tts_play, raw JSON: %s", text_json[:80])
        try:
            text = json.loads(text_json)
            _handle_tts_play(text, eval_fn)
        except json.JSONDecodeError as e:
            logger.debug("JSON decode error for tts_play: %s", e)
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

    from .story_service import generate_story

    config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

    def _do_call():
        logger.debug("Starting LLM call in background thread")
        story, prompt, error = generate_story(mw.col, config, deck_id=deck_id, card_ids=card_ids)
        logger.debug("generate_story completed, story=%s, error=%s", story is not None, error)

        def _update_ui():
            if error:
                eval_fn(
                    f"document.getElementById('story-status').innerText = 'Error: {error}';"
                    "onStoryComplete(false);"
                )
            elif story:
                escaped_story = html_module.escape(story)
                messages = [
                    {"role": "user", "content": prompt or ""},
                    {"role": "assistant", "content": story}
                ]
                messages_json = json.dumps(messages)

                eval_fn(
                    f"document.getElementById('story-status').innerText = ''; "
                    f"document.getElementById('story-result').innerHTML = {json.dumps(escaped_story)}; "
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
        story, updated_conversation, error = refine_story(config, conversation, tweak_prompt)

        def _update_ui():
            if error:
                eval_fn(
                    f"document.getElementById('story-status').innerText = 'Error: {error}';"
                    "onStoryComplete(false);"
                )
            elif story:
                escaped_story = html_module.escape(story)
                messages_json = json.dumps(updated_conversation)

                eval_fn(
                    f"document.getElementById('story-status').innerText = ''; "
                    f"document.getElementById('story-result').innerHTML = {json.dumps(escaped_story)}; "
                    f"window.storyConversation = {messages_json};"
                    f"onStoryComplete(true);"
                )

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_call, daemon=True).start()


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
            if error:
                safe_error = error.replace("'", "\\'").replace("\n", " ")
                eval_fn(f"onTTSError('{safe_error}');")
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

            # Escape file path for JS string
            safe_path = file_path.replace("\\", "\\\\").replace("'", "\\'")

            eval_fn(
                f"onTTSReady('{b64_audio}', '{mime_type}', '{safe_path}');"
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
            safe_error = str(e).replace("'", "\\'")
            eval_fn(f"onTTSError('Save failed: {safe_error}');")
