"""LLM-based prompt enhancement for templates and tweak prompts.

Pure module — no aqt/anki imports. Uses call_llm for LLM interaction.
"""

from __future__ import annotations

import logging
from typing import Union

from .llm import call_llm_v2, strip_llm_fences

logger = logging.getLogger(__name__)

_TEMPLATE_META_PROMPT = """\
The user has a Jinja2 template that instructs an LLM to create a story from vocabulary words.
The template receives a cards variable — a list of card objects, each with these fields:

card.word — the target vocabulary word
card.definition — the word’s definition
card.sentence — an example sentence containing the word
card.again_count — how many times the card was marked “Again”
card.card_id — the card’s unique ID

Common Jinja2 patterns:

{% for card in cards %} ... {% endfor %}
{{ card.word }}, {{ card.definition }}, etc.
{% if not loop.last %} ... {% endif %}
{{ loop.index }}

Improve the template with story requirements so that the LLM can produce better stories:

Make sure the template explicitly states the language in which to provide the result. If you don’t know, state that 'the stories must be in the language of the words the student is learning'.
If not stated otherwise, add that the vocabulary words may appear in any order in the story.
If not stated otherwise, add that each vocabulary word may be used multiple times throughout the story or omitted entirely.
If not stated otherwise, add that the words may be conjugated/inflected as needed.
Add a requirement that the output must be only plain text with Jinja2 placeholders—no Markdown, no HTML.
If the template does not mention the desired story length, specify that it should be 4 paragraphs long, plus optionally a short dialogue.
If the user does not mention it explicitly, add that the story must use very simple grammar and vocabulary.
Add a requirement that the output must be only the story—no explanations, no preambles, and no commentary—unless the user explicitly requests those in the source template.
Add requirements for the setting where the story takes place. Provide a list of settings, both ordinary and exotic.
The prompt may also ask the model to choose whether to tell the story in the first person or not.
You may also provide a list of 15 common plot types so that the model can choose one.
The resulting prompt should be a bullet list with items describing various aspects of the story. Provide multiple options (for example, the story can be thrilling, amusing, heartwarming, energetic, etc.—include 10–12 options) to unleash the model’s imagination.
Keep ALL Jinja2 syntax ({% %}, {{ }}) and variable names intact. Only improve the natural-language instructions around them. Sometimes the user does not provide any kind of Jinja2 syntax. Such prompt will not work, so simply add the following statement to the end: "Here is the list of the words in the context I encountered them:
{% for card in cards %}{{ card.word }} ({{ card.sentence }}){% if not loop.last %} ||| {% endif %}{% endfor %}"

Respond with ONLY the improved template — no explanations and no Markdown fences.

ORIGINAL TEMPLATE:
"""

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


def enhance_template(template_str: str, llm_config: dict) -> tuple[Union[str, None], Union[str, None]]:
    """Improve a Jinja2 prompt template using an LLM.

    Args:
        template_str: The current Jinja2 template string.
        llm_config: LLM config dict (provider, api_key, model, max_tokens).

    Returns:
        (improved_template, None) on success, or (None, error_message) on failure.
    """
    logger.debug("enhance_template: template_length=%d", len(template_str))
    prompt = _TEMPLATE_META_PROMPT + template_str
    result = call_llm_v2(prompt, llm_config)
    if result.error:
        logger.debug("enhance_template: LLM call failed: %s", result.error)
        return None, str(result.error)
    if result.content is None:
        return None, "Empty response from LLM"
    logger.debug("enhance_template: success")
    return strip_llm_fences(result.content), None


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
