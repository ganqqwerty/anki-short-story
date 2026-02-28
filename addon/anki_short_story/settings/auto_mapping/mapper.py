"""Core auto-mapping logic — LLM calls, retry, orchestration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Union, cast

from ...llm import call_llm_v2
from .parser import parse_llm_response
from .prompt import build_prompt
from .sampler import fetch_sample_cards
from .types import AutoMappingResult, FieldMapping

if TYPE_CHECKING:
    from anki.collection import Collection
    from anki.models import NotetypeId

logger = logging.getLogger(__name__)


def call_llm_with_retry(
    messages: list[dict[str, str]],
    llm_config: dict,
    valid_field_names: list[str],
    max_retries: int = 2,
) -> tuple[ Union[FieldMapping, None], bool, str | None]:
    """Call LLM and retry on malformed JSON responses.

    On each failed parse, appends the bad response and a correction request
    to the conversation, then retries.
    """
    conversation = list(messages)

    logger.debug("call_llm_with_retry: max_retries=%d", max_retries)
    for attempt in range(1 + max_retries):
        result = call_llm_v2(conversation, llm_config)

        if result.error:
            logger.debug("call_llm_with_retry: LLM call failed: %s", result.error)
            return None, False, str(result.error)

        if result.content is None:
            return None, False, "Empty response from LLM"

        mapping, not_language, error = parse_llm_response(result.content, valid_field_names)

        if error is None:
            return mapping, not_language, None

        logger.debug(
            "auto_mapping attempt %d/%d failed: %s",
            attempt + 1, 1 + max_retries, error,
        )

        if attempt < max_retries:
            # Append failed response and correction request for retry
            conversation.append({"role": "assistant", "content": result.content})
            conversation.append({"role": "user", "content": (
                f"Your response was not valid. Error: {error}. "
                f"Valid field names are: {valid_field_names}. "
                f"Please respond with ONLY a valid JSON object."
            )})

    return None, False, f"Failed after {1 + max_retries} attempts. Last error: {error}"


def auto_map_note_type(
    col: Collection,
    model_id: int,
    llm_config: dict,
) -> AutoMappingResult:
    """Auto-detect field mappings for a single note type using LLM.

    Args:
        col: Anki collection (for sample cards and field names)
        model_id: The note type's model ID
        llm_config: LLM config dict with provider, api_key, model, max_tokens

    Returns:
        AutoMappingResult with mapping, not_language flag, or error.
    """
    logger.debug("auto_map_note_type: model_id=%s", model_id)
    model = col.models.get(cast("NotetypeId", model_id))
    if model is None:
        return AutoMappingResult(
            model_id=model_id, model_name="(unknown)",
            mapping=None, not_language=False,
            error="Note type not found",
        )

    model_name = model.get("name", "(unnamed)")
    field_names = [f["name"] for f in model["flds"]]

    if len(field_names) < 3:
        return AutoMappingResult(
            model_id=model_id, model_name=model_name,
            mapping=None, not_language=False,
            error=f"Note type has only {len(field_names)} fields (need at least 3)",
        )

    sample_cards = fetch_sample_cards(col, model_id, field_names)
    messages = build_prompt(model_name, field_names, sample_cards)
    mapping, not_language, error = call_llm_with_retry(
        messages, llm_config, field_names,
    )

    if not_language:
        result_status = "not_language"
    elif error:
        result_status = f"error: {error}"
    else:
        result_status = "success"

    logger.debug(
        "auto_map_note_type: model_id=%s result=%s",
        model_id,
        result_status,
    )
    return AutoMappingResult(
        model_id=model_id, model_name=model_name,
        mapping=mapping, not_language=not_language,
        error=error,
    )


def auto_map_all_note_types(
    col: Collection,
    llm_config: dict,
    skip_model_ids: Union[set[int], None] = None,
) -> list[AutoMappingResult]:
    """Auto-detect field mappings for all note types.

    Args:
        col: Anki collection
        llm_config: LLM config dict
        skip_model_ids: Model IDs to skip (e.g. already manually mapped)

    Returns:
        List of AutoMappingResult, one per note type attempted.
    """
    skip = skip_model_ids or set()
    all_nts = list(col.models.all_names_and_ids())
    logger.debug("auto_map_all_note_types: total=%d, skip=%d", len(all_nts), len(skip))
    results: list[AutoMappingResult] = []

    for nt in all_nts:
        if nt.id in skip:
            continue
        results.append(auto_map_note_type(col, nt.id, llm_config))

    logger.debug("auto_map_all_note_types: %d results", len(results))
    return results
