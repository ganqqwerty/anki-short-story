"""
Pure story generation logic — no UI dependencies.

This module provides the core story generation functionality that can be
reused by different UI contexts (congrats page, reviewer menu, etc.).
"""

from __future__ import annotations

import logging
import random
import threading
from typing import Any

from .prompt_pipeline import annotated_mode as annotated_prompt_mode
from .prompt_pipeline import normal_mode as normal_prompt_mode
from .prompt_pipeline.annotated_mode import (
    ANNOTATED_MIN_MAX_TOKENS,
    ANNOTATED_RETRY_MIN_MAX_TOKENS,
    call_annotated_llm_with_retry,
    extract_visible_cards_from_conversation,
    process_annotated_response,
)
from .prompt_pipeline.core import (
    DEFAULT_PROMPT_TEMPLATE,
    assemble_preview_prompt,
    assemble_story_prompt,
)
from .prompt_pipeline.core import (
    build_variable_context as pipeline_build_variable_context,
)

logger = logging.getLogger(__name__)

_ANNOTATED_SUPPORTED_PROVIDERS = frozenset({"openai", "gemini", "local"})
_ANNOTATED_MIN_MAX_TOKENS = ANNOTATED_MIN_MAX_TOKENS
_ANNOTATED_RETRY_MIN_MAX_TOKENS = ANNOTATED_RETRY_MIN_MAX_TOKENS

# Thread-local storage for annotated data passing between generate_story
# and _op_generate_story (which run on the same background thread).
_tls = threading.local()


def get_last_story_data() -> dict[str, Any] | None:
    """Return the last annotated story data from generate_story, or None."""
    return getattr(_tls, "last_story_data", None)


def get_last_card_map() -> dict[int, dict[str, str]] | None:
    """Return the last card map from generate_story, or None."""
    return getattr(_tls, "last_card_map", None)


def get_last_visible_cards() -> list[dict[str, Any]] | None:
    """Return the visible cards used for the last generated story, or None."""
    return getattr(_tls, "last_visible_cards", None)


def get_last_raw_llm_answer() -> str | None:
    """Return the raw LLM answer from the last generate/tweak operation, or None."""
    return getattr(_tls, "last_raw_llm_answer", None)


def _clear_last_generation_state() -> None:
    """Clear thread-local state shared between generation and bridge handlers."""
    _tls.last_story_data = None
    _tls.last_card_map = None
    _tls.last_visible_cards = None
    _tls.last_raw_llm_answer = None


def _serialize_visible_cards(card_data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return the conversation-safe visible-card metadata for generated stories."""
    return [
        {
            "card_id": card["card_id"],
            "word": card.get("word", ""),
            "definition": card.get("definition", ""),
            "sentence": card.get("sentence", ""),
        }
        for card in card_data
    ]


def _supports_annotated_mode(provider: str) -> bool:
    """Return whether the provider supports enforced structured output."""
    return provider in _ANNOTATED_SUPPORTED_PROVIDERS


def get_language_settings_error(config: dict[str, Any]) -> str | None:
    """Return an actionable error when prompt-level language settings are missing."""
    if not config.get("target_language"):
        return "Story generation requires target_language. Set it in Settings -> Prompt."
    if not config.get("translation_language"):
        return "Story generation requires translation_language. Set it in Settings -> Prompt."
    return None


def _prompt_mode_plugin(config: dict[str, Any]) -> Any:
    """Return the prompt plugin matching the current mode."""
    return annotated_prompt_mode if config.get("annotated_mode") else normal_prompt_mode


def _build_story_prompt(
    config: dict,
    card_data: list[dict],
) -> tuple[str | None, list[str]]:
    """Render the final prompt that will be sent to the LLM."""
    assembly = assemble_story_prompt(card_data, config, _prompt_mode_plugin(config))
    if assembly is None:
        return None, []
    return assembly.prompt, assembly.changes

# Default prompt template used when user hasn't configured a custom one
DEFAULT_PROMPT = DEFAULT_PROMPT_TEMPLATE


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


def _annotated_generation_config_error(config: dict, llm_config: dict) -> str | None:
    language_error = get_language_settings_error(config)
    if language_error is not None:
        return language_error
    if not config.get("annotated_mode"):
        return None
    provider = llm_config.get("provider", "openai")
    if not _supports_annotated_mode(provider):
        return (
            f"Annotated mode is not supported by {provider}. "
            "Switch to OpenAI, Gemini, or Local in Settings → AI services."
        )
    return None


def _prompt_length_error(prompt: str, llm_config: dict) -> str | None:
    max_prompt_tokens = llm_config.get("max_prompt_tokens", 20000)
    estimated_tokens = len(prompt) // 4
    if estimated_tokens <= max_prompt_tokens:
        return None
    return (
        f"Prompt too long: ~{estimated_tokens} tokens "
        f"(limit: {max_prompt_tokens}). "
        "Reduce card count or increase the limit in Settings → AI tab."
    )


def _conversation_length_error(
    messages: list[dict[str, str]],
    llm_config: dict,
) -> str | None:
    max_prompt_tokens = llm_config.get("max_prompt_tokens", 20000)
    total_chars = sum(len(m.get("content", "")) for m in messages)
    estimated_tokens = total_chars // 4
    if estimated_tokens <= max_prompt_tokens:
        return None
    return (
        f"Conversation too long: ~{estimated_tokens} tokens "
        f"(limit: {max_prompt_tokens}). "
        "Start a new story or increase the limit in Settings → AI tab."
    )


def _call_story_llm(
    prompt: str,
    llm_config: dict,
    card_data: list[dict],
    annotated_mode: bool,
):
    if annotated_mode:
        return call_annotated_llm_with_retry(
            prompt,
            llm_config,
            card_data,
            "generate_story",
            logger,
        )
    from .llm import call_llm_v2
    return call_llm_v2(prompt, llm_config)


def _story_result_error(
    result: Any,
    caller: str,
    prompt: str | None,
) -> tuple[str | None, str | None, str | None, bool] | None:
    if result.error:
        logger.debug("%s: LLM call failed: %s", caller, result.error)
        _clear_last_generation_state()
        return None, prompt, str(result.error), False
    if result.content is None:
        logger.debug("%s: Empty response from LLM", caller)
        _clear_last_generation_state()
        return None, prompt, "Empty response from LLM", False
    return None


def _annotated_story_result(
    result: Any,
    prompt: str,
    card_data: list[dict[str, Any]],
) -> tuple[str | None, str | None, str | None, bool]:
    """Finalize annotated generation, preserving only successful thread-local state."""
    story_text, prompt_text, error, is_truncated, story_data, card_map = process_annotated_response(
        result.content, prompt, result.truncated, card_data, logger,
    )
    if error is not None:
        _clear_last_generation_state()
        return story_text, prompt_text, error, is_truncated

    _tls.last_story_data = story_data
    _tls.last_card_map = card_map
    return story_text, prompt_text, error, is_truncated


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
    _clear_last_generation_state()
    logger.info("Generating story: deck_id=%s, card_ids=%s, card_data=%s",
                deck_id, card_ids, "provided" if card_data is not None else "None")

    llm_config = config.get("llm", {})
    if not llm_config.get("api_key", ""):
        logger.debug("generate_story: No API key configured")
        return None, None, "API key not configured. Open Settings to add it.", False

    annotated_error = _annotated_generation_config_error(config, llm_config)
    if annotated_error is not None:
        return None, None, annotated_error, False

    if card_data is None:
        card_data, _unmapped = _fetch_card_data(col, config, deck_id)
        logger.debug("queried card_data: %d cards", len(card_data))

    card_data = _prepare_cards(config, card_data)
    logger.info("Sending %d cards to LLM, words: %s", len(card_data), [c["word"] for c in card_data])

    if not card_data:
        logger.debug("generate_story: No card_data after filtering")
        return None, None, "No problematic cards found.", False

    prompt, prompt_changes = _build_story_prompt(config, card_data)
    if prompt is None:
        logger.debug("generate_story: render_prompt returned None (invalid template)")
        return None, None, "Invalid prompt template.", False
    if prompt_changes:
        logger.info("generate_story: prompt adjustments=%s", ",".join(prompt_changes))

    logger.info("Final prompt to send to LLM (length=%d):\n%s", len(prompt), prompt)

    prompt_error = _prompt_length_error(prompt, llm_config)
    if prompt_error is not None:
        return None, prompt, prompt_error, False

    _tls.last_visible_cards = _serialize_visible_cards(card_data)
    result = _call_story_llm(prompt, llm_config, card_data, bool(config.get("annotated_mode")))
    early_error = _story_result_error(result, "generate_story", prompt)
    if early_error is not None:
        return early_error

    logger.info("Story generation completed: %d cards, %d chars, truncated=%s",
                len(card_data), len(result.content), result.truncated)
    _tls.last_raw_llm_answer = result.content

    if config.get("annotated_mode"):
        return _annotated_story_result(result, prompt, card_data)

    return result.content, prompt, None, result.truncated


def refine_story(
    config: dict,
    conversation: list[dict[str, Any]],
    tweak_prompt: str,
) -> tuple[str | None, list[dict[str, Any]] | None, str | None, bool]:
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
    _clear_last_generation_state()
    llm_config = config.get("llm", {})
    api_key = llm_config.get("api_key", "")

    if not api_key:
        return None, None, "API key not configured. Open Settings to add it.", False

    annotated_error = _annotated_generation_config_error(config, llm_config)
    if annotated_error is not None:
        return None, None, annotated_error, False

    logger.info("Refining story with tweak: %.50s", tweak_prompt)

    # Build updated conversation with the tweak prompt
    base_conversation = list(conversation)
    messages = [
        {
            "role": str(message.get("role", "user")),
            "content": str(message.get("content", "")),
        }
        for message in base_conversation
    ]
    updated_conversation = base_conversation + [{"role": "user", "content": tweak_prompt}]
    messages.append({"role": "user", "content": tweak_prompt})

    conversation_error = _conversation_length_error(messages, llm_config)
    if conversation_error is not None:
        return None, None, conversation_error, False

    visible_cards: list[dict[str, Any]] = []
    if config.get("annotated_mode"):
        visible_cards = extract_visible_cards_from_conversation(base_conversation, logger)
        if not visible_cards:
            logger.warning(
                "refine_story: no visible-card metadata recovered from conversation before generation; "
                "card relinking may be incomplete",
            )
        result = call_annotated_llm_with_retry(
            messages,
            llm_config,
            visible_cards,
            "refine_story",
            logger,
        )
    else:
        from .llm import call_llm_v2
        result = call_llm_v2(messages, llm_config)

    if result.error:
        logger.debug("refine_story: LLM call failed: %s", result.error)
        _clear_last_generation_state()
        return None, None, str(result.error), False

    if result.content is None:
        logger.debug("refine_story: Empty response from LLM")
        _clear_last_generation_state()
        return None, None, "Empty response from LLM", False

    _tls.last_raw_llm_answer = result.content

    if config.get("annotated_mode"):
        refined_story, _prompt, parse_error, _truncated, story_data, card_map = process_annotated_response(
            result.content,
            None,
            result.truncated,
            visible_cards,
            logger,
        )
        _tls.last_story_data = story_data
        _tls.last_card_map = card_map
        if parse_error:
            _clear_last_generation_state()
            return None, None, parse_error, False

        updated_conversation.append({"role": "assistant", "content": refined_story or ""})
        logger.info(
            "Story refinement completed: %d chars, truncated=%s",
            len(refined_story or ""),
            result.truncated,
        )
        return refined_story, updated_conversation, None, result.truncated

    # Append assistant response to conversation
    updated_conversation.append({"role": "assistant", "content": result.content})

    logger.info("Story refinement completed: %d chars, truncated=%s", len(result.content), result.truncated)
    return result.content, updated_conversation, None, result.truncated


def render_story_prompt(
    cards: list[dict],
    template: str,
    extra_context: dict[str, str] | None = None,
    config: dict[str, Any] | None = None,
) -> str | None:
    """Assemble a backend-owned prompt with XML cards plus instructions.

    This is a wrapper around prompt.render_prompt() that provides a
    service-layer API for UI modules to use without directly importing
    core logic modules.

    ``extra_context`` is ignored and kept only to avoid broad callsite churn
    while the prompt pipeline becomes the sole assembly path.
    """
    del extra_context
    assembled = assemble_story_prompt(
        cards,
        {
            **(config or {}),
            "llm": {
                **((config or {}).get("llm", {})),
                "prompt_template": template,
            },
        },
        _prompt_mode_plugin(config or {}),
    )
    if assembled is None:
        return None
    return assembled.prompt


def build_variable_context(config: dict) -> dict[str, str]:
    """Build a dict of randomly-chosen values from prompt_variables in config.

    Each variable contributes one randomly-selected value to the context.
    Variables with an empty values list are skipped.

    Args:
        config: Add-on config dict (may contain ``prompt_variables`` key).

    Returns:
        Dict mapping variable name → chosen value. Empty dict if no variables.
    """
    return pipeline_build_variable_context(config)


def render_prompt_preview(
    template: str,
    config: dict[str, Any],
) -> tuple[str | None, dict[str, str]]:
    """Render a prompt template with sample variable values for preview.

    Used by the settings Prompt tab to show what the prompt will look like
    with one randomly-chosen value per variable substituted in.

    Args:
        template: Jinja2 template string.
        config: Prompt preview config, including prompt variables and mode bits.

    Returns:
        Tuple of (rendered_text_or_None, choices_used). choices_used maps
        variable name to the randomly-chosen value that was used in the render.
    """
    preview = assemble_preview_prompt(template, config, _prompt_mode_plugin(config))
    if preview is None:
        return None, {}
    return preview.prompt, preview.variable_choices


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
