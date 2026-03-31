"""
Pure story generation logic — no UI dependencies.

This module provides the core story generation functionality that can be
reused by different UI contexts (congrats page, reviewer menu, etc.).
"""

from __future__ import annotations

import json
import logging
import random
import threading
from typing import Any

logger = logging.getLogger(__name__)

# Thread-local storage for annotated data passing between generate_story
# and _op_generate_story (which run on the same background thread).
_tls = threading.local()


def get_last_story_data() -> dict[str, Any] | None:
    """Return the last annotated story data from generate_story, or None."""
    return getattr(_tls, "last_story_data", None)


def get_last_card_map() -> dict[int, dict[str, str]] | None:
    """Return the last card map from generate_story, or None."""
    return getattr(_tls, "last_card_map", None)

# Default prompt template used when user hasn't configured a custom one
DEFAULT_PROMPT = """Please create a short story with the words I need to learn.
I will give you a list of words, and in brackets, there will be a context in which I encountered them.
The order in which the words occur in text is not important: plot is first and foremost priority.
The story should include 3 paragraphs of text and maybe a small dialog fragment.
You can use the words in multiple places, or you can omit some of them if they don't fit the story.

The separator is |||.
Here is the list of the words in the context I encountered them:
{% for card in cards %}{{ card.word }} ({{ card.sentence }}){% if not loop.last %} ||| {% endif %}{% endfor %}"""


def get_cards_for_story_with_strategy(
    col,
    config: dict,
    strategy: str,
    days_back: int,
    suspended: str,
    limit: int | None = None,
    deck_id: int | None = None,
) -> tuple[list[dict], list[str]]:
    """Get cards using a specific strategy, days_back, and suspended filter.

    This is called by the refresh_cards bridge command when the user changes
    any of the three dropdown controls in the story generator widget.

    Args:
        col: Anki collection object
        config: Add-on config dict
        strategy: Strategy name (e.g. 'most_fails', 'hardest')
        days_back: Number of days to look back (0 = today only, 1 = today + yesterday, etc.)
        suspended: Suspended filter ('exclude', 'include', 'only')
        limit: Override card limit (None = use config default)
        deck_id: Filter to specific deck (None = all decks)

    Returns:
        Tuple of (card_data, unmapped_note_types) where:
        - card_data: List of card data dicts with word, definition, sentence, again_count, card_id.
        - unmapped_note_types: List of note type names that were skipped due to missing mappings.
    """
    from .card_strategies import extract_card_data_by_strategy

    card_sel = config.get("card_selection", {})
    limit = limit or card_sel.get("limit", 10)

    cards, unmapped_note_types = extract_card_data_by_strategy(
        col, config,
        strategy=strategy,
        limit=limit,
        days_back=days_back,
        suspended=suspended,
        deck_id=deck_id,
    )
    logger.debug(
        "get_cards_for_story_with_strategy: strategy=%s days_back=%d suspended=%s → %d cards",
        strategy, days_back, suspended, len(cards),
    )

    # Log context if no cards found to help debug why
    if not cards:
        from .card_strategies import (
            FSRS_STRATEGIES,
            has_cards_by_strategy,
            is_fsrs_enabled,
        )

        mappings = config.get("mappings", {})
        has_any_cards = has_cards_by_strategy(col, days_back, suspended, deck_id)
        fsrs_enabled = is_fsrs_enabled(col, deck_id) if deck_id else False

        logger.info(
            "No cards found: strategy=%s, days_back=%d, suspended=%s, deck_id=%s, "
            "mapped_note_types=%d, has_cards_in_period=%s, fsrs_enabled=%s",
            strategy, days_back, suspended, deck_id,
            len(mappings), has_any_cards, fsrs_enabled
        )

        if strategy in FSRS_STRATEGIES and not fsrs_enabled:
            logger.info("FSRS strategy selected but FSRS is not enabled for this deck")

    return cards, unmapped_note_types


def get_card_data_by_ids(
    col,
    config: dict,
    card_ids: list[int],
) -> list[dict]:
    """Extract field data for specific card IDs.

    This is used when the caller already knows which cards to include
    (e.g. the user selected cards via strategy dropdowns). It extracts
    word/definition/sentence data without re-running strategy selection.

    Args:
        col: Anki collection object
        config: Add-on config dict
        card_ids: List of card IDs to extract data for.

    Returns:
        List of card data dicts with word, definition, sentence, again_count, card_id.
    """
    from .problematic_cards import extract_single_card

    mappings: dict[str, dict[str, str]] = config.get("mappings", {})
    card_data: list[dict] = []
    for cid in card_ids:
        entry = extract_single_card(col, cid, "", mappings)
        if entry is not None:
            card_data.append(entry)

    words = [c["word"] for c in card_data]
    logger.info("get_card_data_by_ids: %d/%d cards extracted, words: %s", len(card_data), len(card_ids), words)
    return card_data


def _fetch_card_data(
    col, config: dict, deck_id: int | None,
) -> tuple[list[dict], list[str]]:
    """Fetch card data using strategy from config defaults."""
    card_sel = config.get("card_selection", {})
    return get_cards_for_story_with_strategy(
        col, config,
        strategy=card_sel.get("strategy", "most_fails"),
        days_back=card_sel.get("days_back", 0),
        suspended=card_sel.get("suspended", "exclude"),
        deck_id=deck_id,
    )


def _prepare_cards(config: dict, card_data: list[dict]) -> list[dict]:
    """Optionally randomize card order based on config."""
    if config.get("card_selection", {}).get("randomize_order", False):
        card_data = list(card_data)
        random.shuffle(card_data)
        logger.debug("Randomized card order")
    return card_data


def generate_story(
    col,
    config: dict,
    deck_id: int | None = None,
    card_ids: list[int] | None = None,
    card_data: list[dict] | None = None,
) -> tuple[str | None, str | None, str | None, bool]:
    """Generate a story from problematic cards.

    This is the core story generation function with no UI dependencies.
    It can be called from any UI context (congrats page, reviewer menu, etc.).

    Args:
        col: Anki collection object
        config: Add-on config dict
        deck_id: Filter to specific deck (None = all decks)
        card_ids: Filter to specific cards (None = all matching cards).
                  Ignored when card_data is provided.
        card_data: Pre-fetched card data dicts. When provided, skips
                   the card query step entirely.

    Returns:
        Tuple of (story_text, prompt, error_message, truncated):
        - On success: (story, prompt, None, truncated)
        - On failure: (None, None, error_message, False)
    """
    from .llm import call_llm_v2
    from .prompt import render_prompt

    logger.info("Generating story: deck_id=%s, card_ids=%s, card_data=%s",
                deck_id, card_ids, "provided" if card_data is not None else "None")

    llm_config = config.get("llm", {})
    if not llm_config.get("api_key", ""):
        logger.debug("generate_story: No API key configured")
        return None, None, "API key not configured. Open Settings to add it.", False

    if config.get("annotated_mode"):
        if not config.get("target_language"):
            return None, None, "Annotated mode requires target_language. Set it in Settings \u2192 Annotated mode tab.", False
        if not config.get("translation_language"):
            return None, None, "Annotated mode requires translation_language. Set it in Settings \u2192 Annotated mode tab.", False

    if card_data is None:
        card_data, _unmapped = _fetch_card_data(col, config, deck_id)
        logger.debug("queried card_data: %d cards", len(card_data))

    card_data = _prepare_cards(config, card_data)
    logger.info("Sending %d cards to LLM, words: %s", len(card_data), [c["word"] for c in card_data])

    if not card_data:
        logger.debug("generate_story: No card_data after filtering")
        return None, None, "No problematic cards found.", False

    # Render prompt
    template = llm_config.get("prompt_template", "")
    variable_context = build_variable_context(config)
    prompt = render_prompt(card_data, template, extra_context=variable_context)
    if prompt is None:
        logger.debug("generate_story: render_prompt returned None (invalid template)")
        return None, None, "Invalid prompt template.", False

    logger.info("Final prompt to send to LLM (length=%d):\n%s", len(prompt), prompt)

    # Estimate token count (~4 chars per token) and enforce limit
    max_prompt_tokens = llm_config.get("max_prompt_tokens", 20000)
    estimated_tokens = len(prompt) // 4
    if estimated_tokens > max_prompt_tokens:
        return None, prompt, (
            f"Prompt too long: ~{estimated_tokens} tokens "
            f"(limit: {max_prompt_tokens}). "
            "Reduce card count or increase the limit in Settings → AI tab."
        ), False

    # Inject structured output schema for annotated mode
    if config.get("annotated_mode"):
        from .annotated_schema import ANNOTATED_STORY_SCHEMA
        llm_config = {**llm_config, "structured_output": {"schema": ANNOTATED_STORY_SCHEMA}}

    result = call_llm_v2(prompt, llm_config)

    if result.error:
        logger.debug("generate_story: LLM call failed: %s", result.error)
        _tls.last_story_data = None
        _tls.last_card_map = None
        return None, prompt, str(result.error), False

    if result.content is None:
        logger.debug("generate_story: Empty response from LLM")
        _tls.last_story_data = None
        _tls.last_card_map = None
        return None, prompt, "Empty response from LLM", False

    logger.info("Story generation completed: %d cards, %d chars, truncated=%s",
                len(card_data), len(result.content), result.truncated)

    if config.get("annotated_mode"):
        return _process_annotated_response(
            result.content, prompt, result.truncated, card_data,
        )

    _tls.last_story_data = None
    _tls.last_card_map = None
    return result.content, prompt, None, result.truncated


def _process_annotated_response(
    content: str,
    prompt: str | None,
    truncated: bool,
    card_data: list[dict],
) -> tuple[str | None, str | None, str | None, bool]:
    """Parse, validate, mark, and resolve card links for annotated response."""
    from .annotated_parsing import mark_sentences, reconstruct_story_text
    from .annotated_schema import validate_annotated_response
    from .card_linker import build_card_map, resolve_card_links
    from .llm import strip_llm_fences

    raw = strip_llm_fences(content)
    try:
        story_data = json.loads(raw)
    except json.JSONDecodeError:
        logger.debug("Annotated mode: invalid JSON from LLM")
        _tls.last_story_data = None
        _tls.last_card_map = None
        return None, prompt, "Annotated mode: LLM returned invalid JSON.", False

    try:
        validate_annotated_response(story_data)
    except ValueError as e:
        logger.debug("Annotated mode: schema validation failed: %s", e)
        _tls.last_story_data = None
        _tls.last_card_map = None
        return None, prompt, f"Annotated mode: Invalid response schema: {e}", False

    marked = mark_sentences(story_data)
    resolved = resolve_card_links(marked, card_data)
    plain_text = reconstruct_story_text(resolved)

    _tls.last_story_data = resolved
    _tls.last_card_map = build_card_map(card_data)
    return plain_text, prompt, None, truncated


def refine_story(
    config: dict,
    conversation: list[dict[str, str]],
    tweak_prompt: str,
) -> tuple[str | None, list[dict[str, str]] | None, str | None, bool]:
    """Refine an existing story by appending a tweak prompt to the conversation.

    Args:
        config: Add-on config dict
        conversation: Existing conversation history (list of message dicts)
        tweak_prompt: The tweak instruction to send as a follow-up

    Returns:
        Tuple of (refined_story, updated_conversation, error_message, truncated):
        - On success: (story, conversation_with_response, None, truncated)
        - On failure: (None, None, error_message, False)
    """
    from .llm import call_llm_v2

    llm_config = config.get("llm", {})
    api_key = llm_config.get("api_key", "")

    if not api_key:
        return None, None, "API key not configured. Open Settings to add it.", False

    logger.info("Refining story with tweak: %.50s", tweak_prompt)

    # Build updated conversation with the tweak prompt
    messages = list(conversation) + [{"role": "user", "content": tweak_prompt}]

    # Estimate token count (~4 chars per token) and enforce limit
    max_prompt_tokens = llm_config.get("max_prompt_tokens", 20000)
    total_chars = sum(len(m.get("content", "")) for m in messages)
    estimated_tokens = total_chars // 4
    if estimated_tokens > max_prompt_tokens:
        return None, None, (
            f"Conversation too long: ~{estimated_tokens} tokens "
            f"(limit: {max_prompt_tokens}). "
            "Start a new story or increase the limit in Settings → AI tab."
        ), False

    # Call LLM with full conversation history
    result = call_llm_v2(messages, llm_config)

    if result.error:
        logger.debug("refine_story: LLM call failed: %s", result.error)
        return None, None, str(result.error), False

    if result.content is None:
        logger.debug("refine_story: Empty response from LLM")
        return None, None, "Empty response from LLM", False

    # Append assistant response to conversation
    messages.append({"role": "assistant", "content": result.content})

    logger.info("Story refinement completed: %d chars, truncated=%s", len(result.content), result.truncated)
    return result.content, messages, None, result.truncated


def render_story_prompt(
    cards: list[dict],
    template: str,
    extra_context: dict[str, str] | None = None,
) -> str | None:
    """Render a prompt template with card data.

    This is a wrapper around prompt.render_prompt() that provides a
    service-layer API for UI modules to use without directly importing
    core logic modules.

    Args:
        cards: List of card data dicts with word/definition/sentence/again_count
        template: Jinja2 template string
        extra_context: Optional dict of additional variables (e.g. from prompt_variables config).

    Returns:
        Rendered prompt string, or None if template is invalid
    """
    from .prompt import render_prompt

    return render_prompt(cards, template, extra_context=extra_context)


def build_variable_context(config: dict) -> dict[str, str]:
    """Build a dict of randomly-chosen values from prompt_variables in config.

    Each variable contributes one randomly-selected value to the context.
    Variables with an empty values list are skipped.

    Args:
        config: Add-on config dict (may contain ``prompt_variables`` key).

    Returns:
        Dict mapping variable name → chosen value. Empty dict if no variables.
    """
    variables: list[dict] = config.get("prompt_variables", [])
    context: dict[str, str] = {}
    for var in variables:
        name: str = var.get("name", "")
        values: list[str] = [v for v in var.get("values", []) if v]
        if name and values:
            # Normalize display name to a valid Jinja2 identifier (spaces → underscores)
            jinja_key = name.replace(" ", "_")
            context[jinja_key] = random.choice(values)

    # Annotated mode: inject target_language and translation_language as template variables
    if config.get("annotated_mode"):
        tl = config.get("target_language", "")
        if tl:
            context["target_language"] = tl
        tr = config.get("translation_language", "")
        if tr:
            context["translation_language"] = tr

    return context


def render_prompt_preview(
    template: str, variables: list[dict]
) -> tuple[str | None, dict[str, str]]:
    """Render a prompt template with sample variable values for preview.

    Used by the settings Prompt tab to show what the prompt will look like
    with one randomly-chosen value per variable substituted in.

    Args:
        template: Jinja2 template string.
        variables: List of ``{name, values}`` dicts.

    Returns:
        Tuple of (rendered_text_or_None, choices_used). choices_used maps
        variable name to the randomly-chosen value that was used in the render.
    """
    from .prompt import render_prompt

    config = {"prompt_variables": variables}
    extra_context = build_variable_context(config)
    return render_prompt([], template, extra_context=extra_context), extra_context


def test_api_connection(config: dict) -> str | None:
    """Test API connection with a minimal prompt.

    This is a wrapper around llm.call_llm() that provides a service-layer
    API for testing LLM connectivity from settings UI.

    Args:
        config: Add-on config dict with llm settings (provider, api_key, model)

    Returns:
        Response string from LLM, or None if the call failed
    """
    from .llm import call_llm_v2

    result = call_llm_v2("Say hello in one word", config)
    return result.content if result.content else None
