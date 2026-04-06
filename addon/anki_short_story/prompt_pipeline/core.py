"""Shared prompt assembly core for normal and annotated generation."""

from __future__ import annotations

import random
from typing import Any

from .. import prompt as prompt_module
from .template_contract import get_template_reference_errors
from .types import PromptAssemblyResult
from .xml_cards import build_cards_xml, get_prompt_card_fields, get_sample_cards

DEFAULT_PROMPT_TEMPLATE = """Write a natural, engaging short story that helps a language learner remember the selected words.
Use the selected words naturally in context instead of forcing them into a list.
Keep the wording clear, the plot coherent, and the language approachable for learners.

Additional constraints:
- Prefer short to medium sentences unless the user instructions say otherwise.
- Make difficult words understandable from context.
- Focus on a memorable situation instead of explaining the word list."""

_CARDS_INTRO = "Here is the list of selected words in XML format:"


def build_variable_context(
    config: dict[str, Any],
    *,
    choices: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build top-level template variables from config."""
    variables: list[dict] = config.get("prompt_variables", [])
    context: dict[str, str] = {}
    selected = choices or {}
    for var in variables:
        name: str = var.get("name", "")
        values: list[str] = [v for v in var.get("values", []) if v]
        if not name or not values:
            continue
        jinja_key = name.replace(" ", "_")
        context[jinja_key] = selected.get(jinja_key, random.choice(values))

    if config.get("annotated_mode"):
        tl = config.get("target_language", "")
        if tl:
            context["target_language"] = tl
        tr = config.get("translation_language", "")
        if tr:
            context["translation_language"] = tr

    return context


def assemble_story_prompt(
    card_data: list[dict[str, Any]],
    config: dict[str, Any],
    plugin: Any,
) -> PromptAssemblyResult | None:
    """Assemble the final prompt used for generation."""
    template = config.get("llm", {}).get("prompt_template", "") or DEFAULT_PROMPT_TEMPLATE
    return _assemble(card_data, config, template, plugin)


def assemble_preview_prompt(
    template: str,
    config: dict[str, Any],
    plugin: Any,
) -> PromptAssemblyResult | None:
    """Assemble a preview prompt with sample cards."""
    preview_config = {
        "prompt_variables": config.get("prompt_variables", []),
        "annotated_mode": config.get("annotated_mode", False),
        "target_language": config.get("target_language", ""),
        "translation_language": config.get("translation_language", ""),
        "llm": {
            "prompt_card_fields": config.get("llm", {}).get("prompt_card_fields", []),
        },
    }
    return _assemble(get_sample_cards(), preview_config, template, plugin)


def _assemble(
    card_data: list[dict[str, Any]],
    config: dict[str, Any],
    template: str,
    plugin: Any,
) -> PromptAssemblyResult | None:
    template_changes: list[str] = []

    forbidden_errors = get_template_reference_errors(template)
    if forbidden_errors:
        return None

    prepared_template, template_changes = plugin.prepare_template(template)
    variable_choices = build_variable_context(config)
    instructions = prompt_module.render_prompt([], prepared_template, extra_context=variable_choices)
    if instructions is None:
        return None

    fields = get_prompt_card_fields(config)
    cards_xml = build_cards_xml(card_data, fields)
    suffix, suffix_changes = plugin.build_suffix(
        card_data,
        config.get("target_language", ""),
        config.get("translation_language", ""),
    )

    prompt = f"{_CARDS_INTRO}\n{cards_xml}\n\n{instructions}{suffix}"
    return PromptAssemblyResult(
        instructions=instructions,
        cards_xml=cards_xml,
        prompt=prompt,
        variable_choices=variable_choices,
        changes=template_changes + suffix_changes,
    )
