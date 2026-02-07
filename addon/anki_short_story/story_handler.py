"""
Story generation handler — processes the "Generate Story" button click.
"""

import html as html_module
import json
import logging
import threading

logger = logging.getLogger(__name__)


def filter_cards_by_ids(
    all_card_data: list[dict],
    card_ids: list[int] | None
) -> list[dict]:
    """Filter card data to only include cards with specified IDs.

    Args:
        all_card_data: List of card data dicts, each containing 'card_id' key.
        card_ids: List of card IDs to keep. If None, returns all cards.

    Returns:
        Filtered list of card data dicts.
    """
    if card_ids is None:
        print("[AnkiStory] filter_cards_by_ids: card_ids is None, returning all cards")
        return all_card_data

    card_id_set = set(card_ids)
    print(f"[AnkiStory] filter_cards_by_ids: filtering to {len(card_id_set)} card IDs: {card_id_set}")

    filtered = [c for c in all_card_data if c["card_id"] in card_id_set]
    print(f"[AnkiStory] filter_cards_by_ids: result has {len(filtered)} cards")

    return filtered


def handle_generate_story(card_ids: list[int] | None = None) -> None:
    """Generate a short story from problematic cards using LLM.

    Args:
        card_ids: Optional list of card IDs to include. If None, uses all cards
                  from extract_card_data(). If provided, filters to just these cards.
    """
    print(f"[AnkiStory] handle_generate_story called with card_ids: {card_ids}")
    print(f"[AnkiStory] card_ids type: {type(card_ids)}, element types: {[type(x) for x in (card_ids or [])]}")

    from aqt import mw
    from .problematic_cards import extract_card_data
    from .prompt import render_prompt
    from .llm import call_llm

    # Show "Generating..." status
    mw.web.eval("document.getElementById('story-status').innerText = 'Generating story...';")

    config = mw.addonManager.getConfig(__name__.split('.')[0])
    llm_config = config.get("llm", {})
    card_sel = config.get("card_selection", {})
    api_key = llm_config.get("api_key", "")

    if not api_key:
        mw.web.eval(
            "document.getElementById('story-status').innerText = "
            "'Error: OpenAI API key not configured. Open Settings to add it.';"
            "onStoryComplete(false);"
        )
        return

    # Extract all card data with filters (always use current deck)
    all_card_data = extract_card_data(
        mw.col,
        config,
        limit=card_sel.get("limit", 10),
        days_back=card_sel.get("days_back", 0),
        deck_id=mw.col.decks.get_current_id()
    )
    print(f"[AnkiStory] all_card_data has {len(all_card_data)} cards: {[c['card_id'] for c in all_card_data]}")

    # Filter to requested card IDs if provided
    card_data = filter_cards_by_ids(all_card_data, card_ids)
    print(f"[AnkiStory] After filtering: {len(card_data)} cards, words: {[c['word'] for c in card_data]}")

    if not card_data:
        print("[AnkiStory] No card_data after filtering, returning early")
        mw.web.eval(
            "document.getElementById('story-status').innerText = 'No problematic cards found.';"
            "onStoryComplete(false);"
        )
        return

    # Render prompt
    print(f"[AnkiStory] Rendering prompt with {len(card_data)} cards")
    print(f"[AnkiStory] Card data for prompt: {card_data}")
    template = llm_config.get("prompt_template", "")
    print(f"[AnkiStory] Prompt template (first 200 chars): {template[:200]}...")
    prompt = render_prompt(card_data, template)
    if prompt is None:
        print("[AnkiStory] render_prompt returned None (invalid template)")
        mw.web.eval(
            "document.getElementById('story-status').innerText = 'Error: Invalid prompt template.';"
            "onStoryComplete(false);"
        )
        return

    print(f"[AnkiStory] Final prompt to send to LLM:\n{prompt}")
    print(f"[AnkiStory] Prompt length: {len(prompt)} chars")

    # Call LLM in background thread
    def _do_call():
        print("[AnkiStory] Starting LLM call in background thread")
        story = call_llm(prompt, llm_config)
        print(f"[AnkiStory] LLM call completed, story length: {len(story) if story else 0}")

        # Update UI on main thread (Qt requirement)
        def _update_ui():
            if story:
                # Store conversation history in JS for future refinements (Feature 7)
                escaped_story = html_module.escape(story)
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
            else:
                mw.web.eval(
                    "document.getElementById('story-status').innerText = "
                    "'Error: Failed to generate story. Check your API key and internet connection.';"
                    "onStoryComplete(false);"
                )

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_call, daemon=True).start()
