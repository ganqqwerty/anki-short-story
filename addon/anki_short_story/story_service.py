"""
Pure story generation logic — no UI dependencies.

This module provides the core story generation functionality that can be
reused by different UI contexts (congrats page, reviewer menu, etc.).
"""

from __future__ import annotations

import json
import logging
import random
import re
import threading
from typing import Any

logger = logging.getLogger(__name__)

_ANNOTATED_SUPPORTED_PROVIDERS = frozenset({"openai", "gemini", "local"})
_LANGUAGE_VAR_RE = re.compile(r"{{\s*Language\s*}}")
_LEGACY_LINKS_MARKER = "\n\nLinks formation:"
_CARD_JSON_START = "BEGIN_SELECTED_CARDS_JSON"
_CARD_JSON_END = "END_SELECTED_CARDS_JSON"
_ANNOTATED_MIN_MAX_TOKENS = 4000
_ANNOTATED_AUTO_MAX_TOKENS_CAP = 12000
_ANNOTATED_RETRY_MIN_MAX_TOKENS = 8000
_ANNOTATED_RETRY_MAX_TOKENS_CAP = 16000

# Thread-local storage for annotated data passing between generate_story
# and _op_generate_story (which run on the same background thread).
_tls = threading.local()


def get_last_story_data() -> dict[str, Any] | None:
    """Return the last annotated story data from generate_story, or None."""
    return getattr(_tls, "last_story_data", None)


def get_last_card_map() -> dict[int, dict[str, str]] | None:
    """Return the last card map from generate_story, or None."""
    return getattr(_tls, "last_card_map", None)


def _supports_annotated_mode(provider: str) -> bool:
    """Return whether the provider supports enforced structured output."""
    return provider in _ANNOTATED_SUPPORTED_PROVIDERS


def _rewrite_template_for_annotated_mode(template: str) -> tuple[str, list[str]]:
    """Remove plain-mode prompt instructions that contradict annotated mode."""
    updated = template
    changes: list[str] = []

    if _LANGUAGE_VAR_RE.search(updated):
        updated = _LANGUAGE_VAR_RE.sub("{{ target_language }}", updated)
        changes.append("replaced_legacy_language_variable")

    if _LEGACY_LINKS_MARKER in updated:
        updated = updated.split(_LEGACY_LINKS_MARKER, 1)[0].rstrip()
        changes.append("removed_legacy_html_linking_block")

    return updated, changes


def _build_annotated_prompt_suffix(
    card_data: list[dict],
    target_language: str,
    translation_language: str,
) -> str:
    """Return the system-managed annotated-mode suffix appended to the prompt."""
    from .annotated_schema import VALID_POS_TAGS

    pos_values = ", ".join(sorted(VALID_POS_TAGS))
    prompt_card_data = [
        {
            "card_id": card["card_id"],
            "word": card.get("word", ""),
            "definition": card.get("definition", ""),
            "sentence": card.get("sentence", ""),
        }
        for card in card_data
    ]

    return (
        "\n\nSYSTEM ANNOTATED MODE REQUIREMENTS\n"
        "- Return ONLY one JSON object. Do not return prose, markdown, HTML, XML, or code fences.\n"
        f"- The story itself must be written in {target_language}.\n"
        f"- All translation fields must be written in {translation_language}.\n"
        "- JSON shape: "
        '{"paragraphs":[{"sentences":[{"original":"...","translation":"...",'
        '"tokens":[{"word":"...","pos":"...","translation":"...","lemma":"...","ipa":"...",'
        '"group":1,"card_id":123,"space_after":true}],"groups":[{"id":1,"phrase":"...","translation":"..."}]}]}]}\n'
        "- Every token object must include all token keys shown above. Use null when a value is unknown or not applicable.\n"
        f"- Allowed POS values: {pos_values}.\n"
        "- Each token.word must match the visible surface text in original exactly.\n"
        "- Do not split decimals, abbreviations, or hyphenated words into multiple tokens.\n"
        "- Punctuation must be separate tokens unless it belongs to one of those unsplittable tokens.\n"
        "- Set group=null for ordinary tokens. Use a positive group id only when the token belongs to an entry in groups.\n"
        "- Leave groups=[] unless the sentence contains a real multi-word or discontinuous expression.\n"
        "- Set space_after=false whenever the next visible character has no separating space.\n"
        "- Reconstructing tokens with space_after must exactly reproduce original.\n"
        "- Use ipa=null when you are unsure. Do not invent pronunciations.\n"
        "- Keep token and group translations concise, usually 1-3 words.\n"
        "- Honor the requested story length and paragraph count. If space is tight, prefer null optional metadata and concise translations before shortening the story itself.\n"
        "- Preserve source card_id on every token or grouped realization derived from a selected card.\n"
        "- Use groups for separable verbs or multi-word expressions when needed.\n"
        "Selected cards with authoritative ids:\n"
        f"{_CARD_JSON_START}\n"
        f"{json.dumps(prompt_card_data, ensure_ascii=False)}\n"
        f"{_CARD_JSON_END}"
    )


def _payload_char_count(payload: str | list[dict[str, str]]) -> int:
    """Return the total character count of the prompt/messages payload."""
    if isinstance(payload, str):
        return len(payload)
    return sum(len(message.get("content", "")) for message in payload)


def _coerce_int(value: object, default: int = 0) -> int:
    """Return int(value) when possible, otherwise *default*."""
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return default
    return default


def _recommended_annotated_max_tokens(
    configured_max_tokens: object,
    payload_chars: int,
    card_count: int,
) -> int:
    """Return a safer completion budget for annotated structured output."""
    configured = _coerce_int(configured_max_tokens)

    heuristic = max(
        _ANNOTATED_MIN_MAX_TOKENS,
        payload_chars // 2,
        card_count * 400,
    )
    if configured >= heuristic:
        return configured
    return min(heuristic, _ANNOTATED_AUTO_MAX_TOKENS_CAP)


def _retry_annotated_max_tokens(current_max_tokens: int) -> int:
    """Return the one-shot retry budget for truncated annotated responses."""
    retry_budget = max(_ANNOTATED_RETRY_MIN_MAX_TOKENS, current_max_tokens * 2)
    if retry_budget <= current_max_tokens:
        return current_max_tokens
    return min(retry_budget, _ANNOTATED_RETRY_MAX_TOKENS_CAP)


def _prepare_annotated_llm_config(
    llm_config: dict,
    payload: str | list[dict[str, str]],
    visible_cards: list[dict[str, Any]],
    caller: str,
) -> dict:
    """Attach schema and raise completion budget for annotated requests."""
    from .annotated_schema import ANNOTATED_STORY_SCHEMA

    payload_chars = _payload_char_count(payload)
    configured_max_tokens = llm_config.get("max_tokens", 0)
    effective_max_tokens = _recommended_annotated_max_tokens(
        configured_max_tokens,
        payload_chars,
        len(visible_cards),
    )
    updated = {
        **llm_config,
        "max_tokens": effective_max_tokens,
        "structured_output": {"schema": ANNOTATED_STORY_SCHEMA},
    }
    if effective_max_tokens != configured_max_tokens:
        logger.info(
            "%s: annotated mode raised max_tokens from %s to %d (card_count=%d payload_chars=%d)",
            caller,
            configured_max_tokens,
            effective_max_tokens,
            len(visible_cards),
            payload_chars,
        )
    else:
        logger.info(
            "%s: annotated mode using configured max_tokens=%d (card_count=%d payload_chars=%d)",
            caller,
            effective_max_tokens,
            len(visible_cards),
            payload_chars,
        )
    logger.info(
        "%s: annotated mode enabled, provider=%s, structured schema attached",
        caller,
        updated.get("provider", "openai"),
    )
    return updated


def _call_annotated_llm_with_retry(
    payload: str | list[dict[str, str]],
    llm_config: dict,
    visible_cards: list[dict[str, Any]],
    caller: str,
):
    """Call annotated structured-output LLM with one retry on truncation."""
    from .llm import call_llm_v2

    prepared_config = _prepare_annotated_llm_config(llm_config, payload, visible_cards, caller)
    result = call_llm_v2(payload, prepared_config)
    if result.error or not result.truncated:
        return result

    retry_max_tokens = _retry_annotated_max_tokens(prepared_config.get("max_tokens", 0))
    if retry_max_tokens <= prepared_config.get("max_tokens", 0):
        logger.warning(
            "%s: annotated structured response hit token limit at max_tokens=%s and no larger retry budget is available",
            caller,
            prepared_config.get("max_tokens"),
        )
        return result

    retry_config = {**prepared_config, "max_tokens": retry_max_tokens}
    logger.warning(
        "%s: annotated structured response hit token limit at max_tokens=%s; retrying once with max_tokens=%d",
        caller,
        prepared_config.get("max_tokens"),
        retry_max_tokens,
    )
    retry_result = call_llm_v2(payload, retry_config)
    if retry_result.truncated:
        logger.warning(
            "%s: annotated structured response still truncated after retry at max_tokens=%d",
            caller,
            retry_max_tokens,
        )
    return retry_result


def _extract_visible_cards_from_conversation(
    conversation: list[dict[str, str]],
) -> list[dict[str, Any]]:
    """Recover visible card metadata from the original annotated prompt."""
    if not conversation:
        return []

    prompt = conversation[0].get("content", "")
    if _CARD_JSON_START not in prompt or _CARD_JSON_END not in prompt:
        return []

    raw_block = prompt.split(_CARD_JSON_START, 1)[1].split(_CARD_JSON_END, 1)[0].strip()
    try:
        data = json.loads(raw_block)
    except json.JSONDecodeError:
        logger.warning("refine_story: failed to parse visible-card JSON from prompt")
        return []

    if not isinstance(data, list):
        return []

    visible_cards: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        card_id = item.get("card_id")
        if not isinstance(card_id, int):
            continue
        visible_cards.append(
            {
                "card_id": card_id,
                "word": item.get("word", ""),
                "definition": item.get("definition", ""),
                "sentence": item.get("sentence", ""),
            }
        )
    return visible_cards


def _build_story_prompt(
    config: dict,
    card_data: list[dict],
    variable_context: dict[str, str],
) -> tuple[str | None, list[str]]:
    """Render the final prompt that will be sent to the LLM."""
    from .prompt import render_prompt

    llm_config = config.get("llm", {})
    template = llm_config.get("prompt_template", "")
    changes: list[str] = []

    if config.get("annotated_mode"):
        template, changes = _rewrite_template_for_annotated_mode(template)

    prompt = render_prompt(card_data, template, extra_context=variable_context)
    if prompt is None:
        return None, changes

    if config.get("annotated_mode"):
        prompt += _build_annotated_prompt_suffix(
            card_data,
            config.get("target_language", ""),
            config.get("translation_language", ""),
        )
        changes.append("appended_annotated_suffix")

    return prompt, changes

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


def _annotated_generation_config_error(config: dict, llm_config: dict) -> str | None:
    if not config.get("annotated_mode"):
        return None

    provider = llm_config.get("provider", "openai")
    if not _supports_annotated_mode(provider):
        return (
            f"Annotated mode is not supported by {provider}. "
            "Switch to OpenAI, Gemini, or Local in Settings → AI services."
        )
    if not config.get("target_language"):
        return "Annotated mode requires target_language. Set it in Settings → Annotated mode tab."
    if not config.get("translation_language"):
        return "Annotated mode requires translation_language. Set it in Settings → Annotated mode tab."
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
        return _call_annotated_llm_with_retry(
            prompt,
            llm_config,
            card_data,
            "generate_story",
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
        _tls.last_story_data = None
        _tls.last_card_map = None
        return None, prompt, str(result.error), False
    if result.content is None:
        logger.debug("%s: Empty response from LLM", caller)
        _tls.last_story_data = None
        _tls.last_card_map = None
        return None, prompt, "Empty response from LLM", False
    return None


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

    variable_context = build_variable_context(config)
    prompt, prompt_changes = _build_story_prompt(config, card_data, variable_context)
    if prompt is None:
        logger.debug("generate_story: render_prompt returned None (invalid template)")
        return None, None, "Invalid prompt template.", False
    if prompt_changes:
        logger.info("generate_story: prompt adjustments=%s", ",".join(prompt_changes))

    logger.info("Final prompt to send to LLM (length=%d):\n%s", len(prompt), prompt)

    prompt_error = _prompt_length_error(prompt, llm_config)
    if prompt_error is not None:
        return None, prompt, prompt_error, False

    result = _call_story_llm(prompt, llm_config, card_data, bool(config.get("annotated_mode")))
    early_error = _story_result_error(result, "generate_story", prompt)
    if early_error is not None:
        return early_error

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
    from .annotated_validation import sanitize_annotated_response
    from .card_linker import build_card_map, resolve_card_links
    from .llm import strip_llm_fences

    raw = strip_llm_fences(content)
    try:
        story_data = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning(
            "Annotated mode: invalid JSON from LLM. response=%s",
            raw,
        )
        _tls.last_story_data = None
        _tls.last_card_map = None
        if truncated:
            return None, prompt, (
                "Annotated mode response was cut off by the token limit before the JSON object finished. "
                "Increase Max tokens or shorten the story prompt."
            ), True
        return None, prompt, "Annotated mode: LLM returned invalid JSON.", False

    validated_story_data, validation_report = sanitize_annotated_response(story_data)
    if validation_report.issue_count:
        logger.warning(
            "Annotated mode: validation summary strict_schema_ok=%s salvageable=%s paragraphs=%d sentences=%d tokens=%d groups=%d dropped_paragraphs=%d dropped_sentences=%d dropped_tokens=%d dropped_groups=%d issues=%d",
            validation_report.strict_schema_ok,
            validation_report.salvageable,
            validation_report.paragraph_count,
            validation_report.sentence_count,
            validation_report.token_count,
            validation_report.group_count,
            validation_report.dropped_paragraphs,
            validation_report.dropped_sentences,
            validation_report.dropped_tokens,
            validation_report.dropped_groups,
            validation_report.issue_count,
        )
        for issue in validation_report.issues:
            logger.warning(
                "Annotated mode: validation issue level=%s path=%s message=%s",
                issue.level,
                issue.path,
                issue.message,
            )
    if validated_story_data is None:
        logger.warning(
            "Annotated mode: validation could not salvage response. response=%s",
            raw,
        )
        _tls.last_story_data = None
        _tls.last_card_map = None
        if truncated:
            return None, prompt, (
                "Annotated mode response was cut off by the token limit before the JSON object finished. "
                "Increase Max tokens or shorten the story prompt."
            ), True
        return None, prompt, "Annotated mode: Response structure was too broken to salvage.", False

    marked = mark_sentences(validated_story_data)
    resolved = resolve_card_links(marked, card_data)
    plain_text = reconstruct_story_text(resolved)
    paragraph_count = len(resolved.get("paragraphs", []))
    sentence_count = sum(len(p.get("sentences", [])) for p in resolved.get("paragraphs", []))
    degraded_sentences = [
        sent.get("original", "")
        for para in resolved.get("paragraphs", [])
        for sent in para.get("sentences", [])
        if sent.get("_interactive") is False
    ]
    reconstruction_mismatches = [
        sent.get("original", "")
        for para in resolved.get("paragraphs", [])
        for sent in para.get("sentences", [])
        if sent.get("_interactive") is not False and sent.get("_reconstruction_ok") is False
    ]
    linked_tokens = sum(
        1
        for para in resolved.get("paragraphs", [])
        for sent in para.get("sentences", [])
        for tok in sent.get("tokens", [])
        if tok.get("card_id") is not None
    )
    logger.info(
        "Annotated mode: parsed story paragraphs=%d sentences=%d linked_tokens=%d degraded_sentences=%d reconstruction_mismatches=%d plain_text_chars=%d",
        paragraph_count, sentence_count, linked_tokens, len(degraded_sentences), len(reconstruction_mismatches), len(plain_text),
    )
    if degraded_sentences:
        logger.info(
            "Annotated mode: degraded sentence originals=%s",
            degraded_sentences,
        )
    if reconstruction_mismatches:
        logger.info(
            "Annotated mode: reconstruction mismatch sentence originals=%s",
            reconstruction_mismatches,
        )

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
    llm_config = config.get("llm", {})
    api_key = llm_config.get("api_key", "")

    if not api_key:
        return None, None, "API key not configured. Open Settings to add it.", False

    annotated_error = _annotated_generation_config_error(config, llm_config)
    if annotated_error is not None:
        return None, None, annotated_error, False

    logger.info("Refining story with tweak: %.50s", tweak_prompt)

    # Build updated conversation with the tweak prompt
    messages = list(conversation) + [{"role": "user", "content": tweak_prompt}]

    conversation_error = _conversation_length_error(messages, llm_config)
    if conversation_error is not None:
        return None, None, conversation_error, False

    visible_cards: list[dict[str, Any]] = []
    if config.get("annotated_mode"):
        visible_cards = _extract_visible_cards_from_conversation(conversation)
        if not visible_cards:
            logger.warning(
                "refine_story: no visible-card metadata recovered from prompt before generation; "
                "card relinking may be incomplete",
            )
        result = _call_annotated_llm_with_retry(
            messages,
            llm_config,
            visible_cards,
            "refine_story",
        )
    else:
        from .llm import call_llm_v2
        result = call_llm_v2(messages, llm_config)

    if result.error:
        logger.debug("refine_story: LLM call failed: %s", result.error)
        return None, None, str(result.error), False

    if result.content is None:
        logger.debug("refine_story: Empty response from LLM")
        return None, None, "Empty response from LLM", False

    if config.get("annotated_mode"):
        refined_story, _prompt, parse_error, _truncated = _process_annotated_response(
            result.content,
            None,
            result.truncated,
            visible_cards,
        )
        if parse_error:
            return None, None, parse_error, False

        messages.append({"role": "assistant", "content": refined_story or ""})
        logger.info(
            "Story refinement completed: %d chars, truncated=%s",
            len(refined_story or ""),
            result.truncated,
        )
        return refined_story, messages, None, result.truncated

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
