"""Annotated-mode prompt plugin."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from .. import llm as llm_module
from ..annotated_parsing import mark_sentences, reconstruct_story_text
from ..annotated_schema import ANNOTATED_STORY_SCHEMA, VALID_POS_TAGS
from ..annotated_validation import sanitize_annotated_response
from ..card_linker import build_card_map, resolve_card_links

_LANGUAGE_VAR_RE = re.compile(r"{{\s*Language\s*}}")
_LEGACY_LINKS_MARKER = "\n\nLinks formation:"
CARD_JSON_START = "BEGIN_SELECTED_CARDS_JSON"
CARD_JSON_END = "END_SELECTED_CARDS_JSON"
ANNOTATED_MIN_MAX_TOKENS = 4000
ANNOTATED_AUTO_MAX_TOKENS_CAP = 12000
ANNOTATED_RETRY_MIN_MAX_TOKENS = 8000
ANNOTATED_RETRY_MAX_TOKENS_CAP = 16000


def prepare_template(template: str) -> tuple[str, list[str]]:
    """Rewrite legacy template bits that conflict with annotated mode."""
    updated = template
    changes: list[str] = []

    if _LANGUAGE_VAR_RE.search(updated):
        updated = _LANGUAGE_VAR_RE.sub("{{ target_language }}", updated)
        changes.append("replaced_legacy_language_variable")

    if _LEGACY_LINKS_MARKER in updated:
        updated = updated.split(_LEGACY_LINKS_MARKER, 1)[0].rstrip()
        changes.append("removed_legacy_html_linking_block")

    return updated, changes


def build_suffix(
    card_data: list[dict],
    target_language: str,
    translation_language: str,
) -> tuple[str, list[str]]:
    """Return the authoritative annotated-mode suffix."""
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

    suffix = (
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
        f"{CARD_JSON_START}\n"
        f"{json.dumps(prompt_card_data, ensure_ascii=False)}\n"
        f"{CARD_JSON_END}"
    )
    return suffix, ["appended_annotated_suffix"]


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


def recommended_annotated_max_tokens(
    configured_max_tokens: object,
    payload_chars: int,
    card_count: int,
) -> int:
    """Return a safer completion budget for annotated structured output."""
    configured = _coerce_int(configured_max_tokens)
    heuristic = max(
        ANNOTATED_MIN_MAX_TOKENS,
        payload_chars // 2,
        card_count * 400,
    )
    if configured >= heuristic:
        return configured
    return min(heuristic, ANNOTATED_AUTO_MAX_TOKENS_CAP)


def retry_annotated_max_tokens(current_max_tokens: int) -> int:
    """Return the one-shot retry budget for truncated annotated responses."""
    retry_budget = max(ANNOTATED_RETRY_MIN_MAX_TOKENS, current_max_tokens * 2)
    if retry_budget <= current_max_tokens:
        return current_max_tokens
    return min(retry_budget, ANNOTATED_RETRY_MAX_TOKENS_CAP)


def prepare_llm_config(
    llm_config: dict[str, Any],
    payload: str | list[dict[str, str]],
    visible_cards: list[dict[str, Any]],
    caller: str,
    logger: logging.Logger,
) -> dict[str, Any]:
    """Attach schema and raise completion budget for annotated requests."""
    payload_chars = _payload_char_count(payload)
    configured_max_tokens = llm_config.get("max_tokens", 0)
    effective_max_tokens = recommended_annotated_max_tokens(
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


def call_annotated_llm_with_retry(
    payload: str | list[dict[str, str]],
    llm_config: dict[str, Any],
    visible_cards: list[dict[str, Any]],
    caller: str,
    logger: logging.Logger,
):
    """Call annotated structured-output LLM with one retry on truncation."""
    prepared_config = prepare_llm_config(llm_config, payload, visible_cards, caller, logger)
    result = llm_module.call_llm_v2(payload, prepared_config)
    if result.error or not result.truncated:
        return result

    retry_max_tokens = retry_annotated_max_tokens(prepared_config.get("max_tokens", 0))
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
    retry_result = llm_module.call_llm_v2(payload, retry_config)
    if retry_result.truncated:
        logger.warning(
            "%s: annotated structured response still truncated after retry at max_tokens=%d",
            caller,
            retry_max_tokens,
        )
    return retry_result


def extract_visible_cards_from_conversation(
    conversation: list[dict[str, str]],
    logger: logging.Logger,
) -> list[dict[str, Any]]:
    """Recover visible card metadata from the original annotated prompt."""
    if not conversation:
        return []

    prompt = conversation[0].get("content", "")
    if CARD_JSON_START not in prompt or CARD_JSON_END not in prompt:
        return []

    raw_block = prompt.split(CARD_JSON_START, 1)[1].split(CARD_JSON_END, 1)[0].strip()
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


def _annotated_json_error(
    prompt: str | None,
    truncated: bool,
    logger: logging.Logger,
    raw: str,
) -> tuple[str | None, str | None, str | None, bool]:
    logger.warning(
        "Annotated mode: invalid JSON from LLM. response=%s",
        raw,
    )
    if truncated:
        return None, prompt, (
            "Annotated mode response was cut off by the token limit before the JSON object finished. "
            "Increase Max tokens or shorten the story prompt."
        ), True
    return None, prompt, "Annotated mode: LLM returned invalid JSON.", False


def process_annotated_response(
    content: str,
    prompt: str | None,
    truncated: bool,
    card_data: list[dict[str, Any]],
    logger: logging.Logger,
) -> tuple[str | None, str | None, str | None, bool, dict[str, Any] | None, dict[int, dict[str, str]] | None]:
    """Parse, validate, mark, and resolve card links for annotated response."""
    raw = llm_module.strip_llm_fences(content)
    try:
        story_data = json.loads(raw)
    except json.JSONDecodeError:
        story, prompt_out, error, trunc = _annotated_json_error(prompt, truncated, logger, raw)
        return story, prompt_out, error, trunc, None, None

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
        if truncated:
            return None, prompt, (
                "Annotated mode response was cut off by the token limit before the JSON object finished. "
                "Increase Max tokens or shorten the story prompt."
            ), True, None, None
        return None, prompt, "Annotated mode: Response structure was too broken to salvage.", False, None, None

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

    return plain_text, prompt, None, truncated, resolved, build_card_map(card_data)
