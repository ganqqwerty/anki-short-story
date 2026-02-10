"""LLM-based prompt enhancement for templates and tweak prompts.

Pure module — no aqt/anki imports. Uses call_llm for LLM interaction.
"""

from __future__ import annotations

import logging

from .llm import call_llm, strip_llm_fences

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

_TWEAK_META_PROMPT = """\
You are an LLM api that improves the tweak requirements for the stories for language learning. \
Our users learn language by reading the stories, there stories include the vocabulary words. \
Sometimes the story is not what the user needed, and the user wants to tweak it. \
The user has a short instruction (a "tweak prompt") that tells an LLM how to \
modify a previously generated story. The tweak should be clear, specific, and \
effective at producing the desired modification while keeping all target \
vocabulary words. 

Improve the `tweak prompt` below. Make it clearer and more effective. Feel free to add some instructions that you think are important. 

Respond with ONLY the improved prompt — no explanations, no markdown fences.

TWEAK PROMPT:
"""


def enhance_template(template_str: str, llm_config: dict) -> tuple[str | None, str | None]:
    """Improve a Jinja2 prompt template using an LLM.

    Args:
        template_str: The current Jinja2 template string.
        llm_config: LLM config dict (provider, api_key, model, max_tokens).

    Returns:
        (improved_template, None) on success, or (None, error_message) on failure.
    """
    logger.debug("enhance_template: template_length=%d", len(template_str))
    prompt = _TEMPLATE_META_PROMPT + template_str
    result = call_llm(prompt, llm_config)
    if result is None:
        logger.debug("enhance_template: LLM call failed")
        return None, "LLM call failed — check your API key and network connection."
    logger.debug("enhance_template: success")
    return strip_llm_fences(result), None


def enhance_tweak(tweak_prompt: str, llm_config: dict) -> tuple[str | None, str | None]:
    """Improve a tweak prompt using an LLM.

    Args:
        tweak_prompt: The current tweak instruction text.
        llm_config: LLM config dict (provider, api_key, model, max_tokens).

    Returns:
        (improved_prompt, None) on success, or (None, error_message) on failure.
    """
    logger.debug("enhance_tweak: tweak_length=%d", len(tweak_prompt))
    prompt = _TWEAK_META_PROMPT + tweak_prompt
    result = call_llm(prompt, llm_config)
    if result is None:
        logger.debug("enhance_tweak: LLM call failed")
        return None, "LLM call failed — check your API key and network connection."
    logger.debug("enhance_tweak: success")
    return strip_llm_fences(result), None
