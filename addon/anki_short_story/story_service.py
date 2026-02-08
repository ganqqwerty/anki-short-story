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
        logger.debug("filter_cards_by_ids: card_ids is None, returning all cards")
        return all_card_data

    card_id_set = set(card_ids)
    logger.debug("filter_cards_by_ids: filtering to %d card IDs: %s", len(card_id_set), card_id_set)

    filtered = [c for c in all_card_data if c["card_id"] in card_id_set]
    logger.debug("filter_cards_by_ids: result has %d cards", len(filtered))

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
    logger.debug("get_cards_for_story: found %d cards for deck_id=%s", len(cards), deck_id)
    return cards


def generate_story(
    col,
    config: dict,
    deck_id: int | None = None,
    card_ids: list[int] | None = None,
) -> tuple[str | None, str | None, str | None]:
    """Generate a story from problematic cards.

    This is the core story generation function with no UI dependencies.
    It can be called from any UI context (congrats page, reviewer menu, etc.).

    Args:
        col: Anki collection object
        config: Add-on config dict
        deck_id: Filter to specific deck (None = all decks)
        card_ids: Filter to specific cards (None = all matching cards)

    Returns:
        Tuple of (story_text, prompt, error_message):
        - On success: (story, prompt, None)
        - On failure: (None, None, error_message)
    """
    from .problematic_cards import extract_card_data
    from .prompt import render_prompt
    from .llm import call_llm

    logger.debug("generate_story called with deck_id=%s, card_ids=%s", deck_id, card_ids)

    # Validate API key
    llm_config = config.get("llm", {})
    api_key = llm_config.get("api_key", "")

    if not api_key:
        logger.debug("generate_story: No API key configured")
        return None, None, "API key not configured. Open Settings to add it."

    # Extract card data
    card_sel = config.get("card_selection", {})
    all_card_data = extract_card_data(
        col,
        config,
        limit=card_sel.get("limit", 10),
        days_back=card_sel.get("days_back", 0),
        deck_id=deck_id
    )
    logger.debug("all_card_data has %d cards: %s", len(all_card_data), [c['card_id'] for c in all_card_data])

    # Filter to requested card IDs if provided
    card_data = filter_cards_by_ids(all_card_data, card_ids)
    logger.debug("After filtering: %d cards, words: %s", len(card_data), [c['word'] for c in card_data])

    if not card_data:
        logger.debug("generate_story: No card_data after filtering")
        return None, None, "No problematic cards found."

    # Render prompt
    logger.debug("Rendering prompt with %d cards", len(card_data))
    logger.debug("Card data for prompt: %s", card_data)
    template = llm_config.get("prompt_template", "")
    logger.debug("Prompt template (first 200 chars): %s...", template[:200])

    prompt = render_prompt(card_data, template)
    if prompt is None:
        logger.debug("generate_story: render_prompt returned None (invalid template)")
        return None, None, "Invalid prompt template."

    logger.debug("Final prompt to send to LLM:\n%s", prompt)
    logger.debug("Prompt length: %d chars", len(prompt))

    # Call LLM (this is blocking - caller should run in background thread)
    logger.debug("Calling LLM...")
    story = call_llm(prompt, llm_config)
    logger.debug("LLM call completed, story length: %d", len(story) if story else 0)

    if story is None:
        return None, prompt, "Failed to generate story. Check your API key and internet connection."

    return story, prompt, None


def refine_story(
    config: dict,
    conversation: list[dict[str, str]],
    tweak_prompt: str,
) -> tuple[str | None, list[dict[str, str]] | None, str | None]:
    """Refine an existing story by appending a tweak prompt to the conversation.

    Args:
        config: Add-on config dict
        conversation: Existing conversation history (list of message dicts)
        tweak_prompt: The tweak instruction to send as a follow-up

    Returns:
        Tuple of (refined_story, updated_conversation, error_message):
        - On success: (story, conversation_with_response, None)
        - On failure: (None, None, error_message)
    """
    from .llm import call_llm

    llm_config = config.get("llm", {})
    api_key = llm_config.get("api_key", "")

    if not api_key:
        return None, None, "API key not configured. Open Settings to add it."

    # Build updated conversation with the tweak prompt
    messages = list(conversation) + [{"role": "user", "content": tweak_prompt}]

    # Call LLM with full conversation history
    story = call_llm(messages, llm_config)

    if story is None:
        return None, None, "Failed to refine story. Check your API key and internet connection."

    # Append assistant response to conversation
    messages.append({"role": "assistant", "content": story})

    return story, messages, None
