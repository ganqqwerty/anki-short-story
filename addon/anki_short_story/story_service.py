"""
Pure story generation logic — no UI dependencies.

This module provides the core story generation functionality that can be
reused by different UI contexts (congrats page, reviewer menu, etc.).
"""

import logging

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


def get_cards_for_story(
    col,
    config: dict,
    deck_id: int | None = None,
) -> list[dict]:
    """Get problematic cards for story generation.

    This is a convenience function to get card data without generating a story.
    Useful for displaying word tags before the user clicks Generate.

    Args:
        col: Anki collection object
        config: Add-on config dict
        deck_id: Filter to specific deck (None = all decks)

    Returns:
        List of card data dicts with word, definition, sentence, again_count, card_id.
    """
    from .problematic_cards import extract_card_data

    card_sel = config.get("card_selection", {})
    cards = extract_card_data(
        col,
        config,
        limit=card_sel.get("limit", 10),
        days_back=card_sel.get("days_back", 0),
        deck_id=deck_id
    )
    print(f"[AnkiStory] get_cards_for_story: found {len(cards)} cards for deck_id={deck_id}")
    return cards


def generate_story(
    col,
    config: dict,
    deck_id: int | None = None,
    card_ids: list[int] | None = None,
) -> tuple[str | None, str | None]:
    """Generate a story from problematic cards.

    This is the core story generation function with no UI dependencies.
    It can be called from any UI context (congrats page, reviewer menu, etc.).

    Args:
        col: Anki collection object
        config: Add-on config dict
        deck_id: Filter to specific deck (None = all decks)
        card_ids: Filter to specific cards (None = all matching cards)

    Returns:
        Tuple of (story_text, error_message). One will always be None:
        - (story, None) on success
        - (None, error_message) on failure
    """
    from .problematic_cards import extract_card_data
    from .prompt import render_prompt
    from .llm import call_llm

    print(f"[AnkiStory] generate_story called with deck_id={deck_id}, card_ids={card_ids}")

    # Validate API key
    llm_config = config.get("llm", {})
    api_key = llm_config.get("api_key", "")

    if not api_key:
        print("[AnkiStory] generate_story: No API key configured")
        return None, "OpenAI API key not configured. Open Settings to add it."

    # Extract card data
    card_sel = config.get("card_selection", {})
    all_card_data = extract_card_data(
        col,
        config,
        limit=card_sel.get("limit", 10),
        days_back=card_sel.get("days_back", 0),
        deck_id=deck_id
    )
    print(f"[AnkiStory] all_card_data has {len(all_card_data)} cards: {[c['card_id'] for c in all_card_data]}")

    # Filter to requested card IDs if provided
    card_data = filter_cards_by_ids(all_card_data, card_ids)
    print(f"[AnkiStory] After filtering: {len(card_data)} cards, words: {[c['word'] for c in card_data]}")

    if not card_data:
        print("[AnkiStory] generate_story: No card_data after filtering")
        return None, "No problematic cards found."

    # Render prompt
    print(f"[AnkiStory] Rendering prompt with {len(card_data)} cards")
    print(f"[AnkiStory] Card data for prompt: {card_data}")
    template = llm_config.get("prompt_template", "")
    print(f"[AnkiStory] Prompt template (first 200 chars): {template[:200]}...")

    prompt = render_prompt(card_data, template)
    if prompt is None:
        print("[AnkiStory] generate_story: render_prompt returned None (invalid template)")
        return None, "Invalid prompt template."

    print(f"[AnkiStory] Final prompt to send to LLM:\n{prompt}")
    print(f"[AnkiStory] Prompt length: {len(prompt)} chars")

    # Call LLM (this is blocking - caller should run in background thread)
    print("[AnkiStory] Calling LLM...")
    story = call_llm(prompt, llm_config)
    print(f"[AnkiStory] LLM call completed, story length: {len(story) if story else 0}")

    if story is None:
        return None, "Failed to generate story. Check your API key and internet connection."

    return story, None
