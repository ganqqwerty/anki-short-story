"""LLM-based prompt enhancement for templates and tweak prompts.

Pure module — no aqt/anki imports. Uses call_llm for LLM interaction.
"""

from __future__ import annotations

import logging
from typing import Union

from .llm import call_llm_v2, strip_llm_fences

logger = logging.getLogger(__name__)

_TWEAK_IDEA_PROMPT = """\
You help users who learn languages by reading short stories containing their vocabulary words. \
After a story is generated, users can "tweak" it — each tweak is a button with a short label \
and a prompt that tells the LLM how to modify the story.

Generate ONE creative, specific tweak idea. Be inventive — go beyond simple adjustments like \
"make it shorter" or "make it easier". Think of fun, surprising, or pedagogically useful ways \
to transform a story (e.g. change the genre, add a plot twist, rewrite as a recipe, turn it \
into a news article, add humor, set it in a specific era, etc.).

The tweak must keep all target vocabulary words in the result.

Do NOT duplicate any of the existing tweaks listed below.

EXISTING TWEAKS:
{existing}

Respond with EXACTLY two lines, no extra text:
LABEL: <short button label, 2-4 words>
PROMPT: <the instruction for the LLM>
"""


def suggest_tweak(
    existing_tweaks: list[str], llm_config: dict,
) -> tuple[Union[str, None], Union[str, None], Union[str, None]]:
    """Generate a new tweak idea using an LLM.

    Args:
        existing_tweaks: Labels of tweaks already present (to avoid duplicates).
        llm_config: LLM config dict (provider, api_key, model, max_tokens).

    Returns:
        (label, prompt, None) on success, or (None, None, error_message) on failure.
    """
    logger.debug("suggest_tweak: existing=%d", len(existing_tweaks))
    existing = "\n".join(f"- {t}" for t in existing_tweaks) if existing_tweaks else "(none)"
    prompt = _TWEAK_IDEA_PROMPT.format(existing=existing)
    result = call_llm_v2(prompt, llm_config)
    if result.error:
        logger.debug("suggest_tweak: LLM call failed: %s", result.error)
        return None, None, str(result.error)
    if result.content is None:
        return None, None, "Empty response from LLM"
    label, tweak_prompt = _parse_tweak_response(strip_llm_fences(result.content))
    if label is None:
        logger.debug("suggest_tweak: failed to parse response: %s", result.content)
        return None, None, "Could not parse LLM response."
    logger.debug("suggest_tweak: label=%s", label)
    return label, tweak_prompt, None


def _parse_tweak_response(text: str) -> tuple[Union[str, None], Union[str, None]]:
    """Parse a LABEL: / PROMPT: response from the LLM.

    Returns:
        (label, prompt) on success, or (None, None) if parsing fails.
    """
    label: Union[str, None] = None
    prompt: Union[str, None] = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("LABEL:"):
            label = stripped[len("LABEL:"):].strip()
        elif stripped.upper().startswith("PROMPT:"):
            prompt = stripped[len("PROMPT:"):].strip()
    if label and prompt:
        return label, prompt
    return None, None
