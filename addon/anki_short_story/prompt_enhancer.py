"""LLM-based prompt enhancement for templates and tweak prompts.

Pure module — no aqt/anki imports. Uses call_llm for LLM interaction.
"""

from __future__ import annotations

import logging

from .llm import call_llm, strip_llm_fences

logger = logging.getLogger(__name__)

_TEMPLATE_META_PROMPT = """\
You are an API specialized at writing requirements for language learning story generation.

The user has a Jinja2 template that instructs an LLM to create a story from vocabulary words.
The template receives a `cards` variable — a list of card objects, each with these fields:
- card.word — the target vocabulary word
- card.definition — the word's definition
- card.sentence — an example sentence containing the word
- card.again_count — how many times the card was marked "Again"
- card.card_id — the card's unique ID

Common Jinja2 patterns:
- {% for card in cards %} ... {% endfor %}
- {{ card.word }}, {{ card.definition }}, etc.
- {% if not loop.last %} ... {% endif %}
- {{ loop.index }}

Improve the template with story requirements, so that the LLM could produce better stories: 
- Make sure that the template says explicitly, in which language to provide the result. If you don't know - write that the stories have to be in the language of the words the student is learning. 
- If it's not written otherwise, add that the vocabulary words can occur in any order in the story
- if it's not written otherwise, add that the each vocabulary word can be used multiple times throughout the story or omitted altogether.
- If it's not written otherwise, add that the the words can be can be conjugated. 
- It's important to add to the requirements that we need only the text with Jinja2 placeholders, no markdown or html
- If the template does not mention the desired size of the story, say that it should be 4 paragraphs long plus possibly a small dialog. 
- If the user does not mention it explicitly, add that the story has to feature very simple grammar and vocabulary. 
- It's an important requirement for a model that we only need a story, no explanation or preambles - unless the user explicitly wants that in the source template. 
- Add requirements for the setting in which the story takes place. Provide a list of settings, both normal and exotic.  
- The prompt can also ask a model to choose between describing the story from the fist person or not. 
- You can also provide a list of 15 common plots so that the model could choose one of them.  

The resulting prompt should be a bullet list with items describing various aspects of the story. Provide multiple options (e.g. the story can be thrilling, amusing, heartwarming or energetic, etc... list 10-12 options) to unleash the imagination of the model.

Keep ALL Jinja2 syntax \
({% %}, {{ }}) and variable names intact. Only improve the natural language \
instructions around them.

Respond with ONLY the improved template — no explanations, no markdown fences.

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
