"""Shared bridge command handling for JavaScript-Python communication.

Both the congrats page and the reviewer dialog use pycmd() to send commands
from JavaScript to Python. The command format and handling logic is identical;
the only difference is the eval target (mw.web.eval vs self.webview.eval).

This module provides that shared logic, parameterised by an eval_fn callback.
"""

import html as html_module
import json
import logging
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)


def get_config() -> dict:
    """Return the add-on configuration dict."""
    from aqt import mw
    config: dict = mw.addonManager.getConfig(__name__.split('.')[0])
    return config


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

    return False


def open_browser(card_id: int) -> None:
    """Open the Anki card browser filtered to a specific card."""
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

    config = get_config()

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

    config = get_config()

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
