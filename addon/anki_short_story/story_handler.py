"""
Story generation handler — processes the "Generate Story" button click from congrats page.

This module handles the UI-specific aspects of story generation for the congrats page.
The core story generation logic is in story_service.py.
"""

import html as html_module
import json
import logging
import threading

logger = logging.getLogger(__name__)


def handle_generate_story(card_ids: list[int] | None = None) -> None:
    """Generate a short story from problematic cards using LLM.

    This is called from the congrats page bridge command. It shows loading state,
    calls the story service in a background thread, and updates the congrats page UI.

    Args:
        card_ids: Optional list of card IDs to include. If None, uses all cards
                  from extract_card_data(). If provided, filters to just these cards.
    """
    print(f"[AnkiStory] handle_generate_story called with card_ids: {card_ids}")
    print(f"[AnkiStory] card_ids type: {type(card_ids)}, element types: {[type(x) for x in (card_ids or [])]}")

    from aqt import mw
    from .story_service import generate_story

    # Show "Generating..." status
    mw.web.eval("document.getElementById('story-status').innerText = 'Generating story...';")

    config = mw.addonManager.getConfig(__name__.split('.')[0])
    deck_id = mw.col.decks.get_current_id()

    # Call LLM in background thread
    def _do_call():
        print("[AnkiStory] Starting LLM call in background thread")
        story, error = generate_story(mw.col, config, deck_id=deck_id, card_ids=card_ids)
        print(f"[AnkiStory] generate_story completed, story={story is not None}, error={error}")

        # Update UI on main thread (Qt requirement)
        def _update_ui():
            if error:
                mw.web.eval(
                    f"document.getElementById('story-status').innerText = 'Error: {error}';"
                    "onStoryComplete(false);"
                )
            else:
                # Store conversation history in JS for future refinements
                escaped_story = html_module.escape(story)

                # Get the prompt for conversation history
                from .problematic_cards import extract_card_data
                from .prompt import render_prompt
                from .story_service import filter_cards_by_ids

                card_sel = config.get("card_selection", {})
                all_card_data = extract_card_data(
                    mw.col, config,
                    limit=card_sel.get("limit", 10),
                    days_back=card_sel.get("days_back", 0),
                    deck_id=deck_id
                )
                card_data = filter_cards_by_ids(all_card_data, card_ids)
                llm_config = config.get("llm", {})
                template = llm_config.get("prompt_template", "")
                prompt = render_prompt(card_data, template) or ""

                messages = [
                    {"role": "user", "content": prompt},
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
