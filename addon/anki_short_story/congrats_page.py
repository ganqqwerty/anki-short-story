"""
Congrats page UI — injects problematic cards and story generator into the congrats screen.

This module handles:
- DOM injection into Anki's congrats page (SvelteKit app)
- Bridge command handling for JavaScript-Python communication
- Background story generation with LLM

The core story generation logic is in story_service.py.
"""

import html as html_module
import json
import logging
import threading

from .problematic_cards import build_html

logger = logging.getLogger(__name__)

_shown_this_session = False


def inject_into_congrats(overview, html: str) -> None:
    """Append HTML into the congrats page.

    The congrats page is a SvelteKit app that renders asynchronously after
    the URL loads.  The JS below polls for the .congrats container and
    appends our content once it appears.  json.dumps handles all escaping
    so the HTML is safe to embed in the JS string literal.

    Note: Scripts in innerHTML don't execute automatically, so after injection
    we find any <script> tags and eval() their content manually.
    """
    overview.mw.web.eval(
        f"""
        (function() {{
            if (document.getElementById('problematic-cards')) return;
            var attempts = 0;
            function tryInject() {{
                var container = document.querySelector('.congrats');
                if (container) {{
                    var div = document.createElement('div');
                    div.id = 'problematic-cards';
                    div.innerHTML = {json.dumps(html)};
                    container.appendChild(div);

                    // Execute scripts (innerHTML doesn't run them automatically)
                    var scripts = div.querySelectorAll('script');
                    scripts.forEach(function(script) {{
                        if (script.type === '' || script.type === 'text/javascript') {{
                            eval(script.textContent);
                        }}
                    }});
                }} else if (attempts < 100) {{
                    attempts++;
                    setTimeout(tryInject, 50);
                }}
            }}
            tryInject();
        }})();
        """
    )


def on_overview_did_refresh(overview) -> None:
    """Hook callback: show problematic cards when review session ends."""
    global _shown_this_session

    if overview.mw.col.sched._is_finished():
        if not _shown_this_session:
            _shown_this_session = True

            from aqt import mw
            config = mw.addonManager.getConfig(__name__.split('.')[0])

            # Read card selection settings
            card_sel = config.get("card_selection", {})
            html = build_html(
                overview.mw.col,
                config,
                limit=card_sel.get("limit", 10),
                days_back=card_sel.get("days_back", 0),
                deck_id=overview.mw.col.decks.get_current_id()
            )
            if html:
                inject_into_congrats(overview, html)
                _setup_bridge_handler(overview)
    else:
        _shown_this_session = False


def _setup_bridge_handler(overview) -> None:
    """Wrap the overview's link handler to intercept our commands."""
    # Save the original handler
    original_handler = overview._linkHandler

    # Create wrapped handler
    def wrapped_handler(url: str) -> bool:
        # Handle generate_story with card IDs
        if url.startswith("generate_story:"):
            card_ids_json = url[len("generate_story:"):]
            logger.debug("Bridge received generate_story, raw JSON: %s", card_ids_json)
            try:
                card_ids = json.loads(card_ids_json)
                logger.debug("Parsed card_ids: %s, types: %s", card_ids, [type(x) for x in card_ids])
            except json.JSONDecodeError as e:
                logger.debug("JSON decode error: %s", e)
                card_ids = None
            _handle_generate_story(card_ids)
            return True

        # Handle tweak_story with conversation history
        if url.startswith("tweak_story:"):
            payload_json = url[len("tweak_story:"):]
            logger.debug("Bridge received tweak_story, raw JSON: %s", payload_json)
            try:
                payload = json.loads(payload_json)
                _handle_tweak_story(payload)
            except json.JSONDecodeError as e:
                logger.debug("JSON decode error for tweak_story: %s", e)
            return True

        # Handle open browser
        if url.startswith("open_browser:"):
            try:
                card_id = int(url[len("open_browser:"):])
                _open_browser_for_card(card_id)
            except ValueError:
                pass
            return True

        result: bool = original_handler(url)
        return result

    # Replace the handler
    overview._linkHandler = wrapped_handler
    overview.web.set_bridge_command(wrapped_handler, overview)


def _open_browser_for_card(card_id: int) -> None:
    """Open browser filtered to specific card."""
    from aqt import mw
    from aqt.browser import Browser

    browser = Browser(mw, search=(f"cid:{card_id}",))
    browser.show()


def _handle_generate_story(card_ids: list[int] | None = None) -> None:
    """Generate a short story from problematic cards using LLM.

    This is called from the congrats page bridge command. It shows loading state,
    calls the story service in a background thread, and updates the congrats page UI.

    Args:
        card_ids: Optional list of card IDs to include. If None, uses all cards
                  from extract_card_data(). If provided, filters to just these cards.
    """
    logger.debug("_handle_generate_story called with card_ids: %s", card_ids)
    logger.debug("card_ids type: %s, element types: %s", type(card_ids), [type(x) for x in (card_ids or [])])

    from aqt import mw
    from .story_service import generate_story

    # Show "Generating..." status
    mw.web.eval("document.getElementById('story-status').innerText = 'Generating story...';")

    config = mw.addonManager.getConfig(__name__.split('.')[0])
    deck_id = mw.col.decks.get_current_id()

    # Call LLM in background thread
    def _do_call():
        logger.debug("Starting LLM call in background thread")
        story, prompt, error = generate_story(mw.col, config, deck_id=deck_id, card_ids=card_ids)
        logger.debug("generate_story completed, story=%s, error=%s", story is not None, error)

        # Update UI on main thread (Qt requirement)
        def _update_ui():
            if error:
                mw.web.eval(
                    f"document.getElementById('story-status').innerText = 'Error: {error}';"
                    "onStoryComplete(false);"
                )
            elif story:
                # Store conversation history in JS for future refinements
                escaped_story = html_module.escape(story)

                messages = [
                    {"role": "user", "content": prompt or ""},
                    {"role": "assistant", "content": story}
                ]
                messages_json = json.dumps(messages)

                mw.web.eval(
                    f"document.getElementById('story-status').innerText = ''; "
                    f"document.getElementById('story-result').innerHTML = {json.dumps(escaped_story)}; "
                    f"window.storyConversation = {messages_json};"
                    f"onStoryComplete(true);"
                )

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_call, daemon=True).start()


def _handle_tweak_story(payload: dict) -> None:
    """Refine an existing story using conversation history.

    Args:
        payload: Dict with 'conversation' (message list) and 'tweak_prompt' (string).
    """
    from aqt import mw
    from .story_service import refine_story

    conversation = payload.get("conversation", [])
    tweak_prompt = payload.get("tweak_prompt", "")

    if not conversation or not tweak_prompt:
        logger.debug("_handle_tweak_story: missing conversation or tweak_prompt")
        return

    config = mw.addonManager.getConfig(__name__.split('.')[0])

    def _do_call():
        story, updated_conversation, error = refine_story(config, conversation, tweak_prompt)

        def _update_ui():
            if error:
                mw.web.eval(
                    f"document.getElementById('story-status').innerText = 'Error: {error}';"
                    "onStoryComplete(false);"
                )
            elif story:
                escaped_story = html_module.escape(story)
                messages_json = json.dumps(updated_conversation)

                mw.web.eval(
                    f"document.getElementById('story-status').innerText = ''; "
                    f"document.getElementById('story-result').innerHTML = {json.dumps(escaped_story)}; "
                    f"window.storyConversation = {messages_json};"
                    f"onStoryComplete(true);"
                )

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_call, daemon=True).start()
