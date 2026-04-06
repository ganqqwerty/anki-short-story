"""Shared prompt assembly core for normal and annotated generation."""

from __future__ import annotations

import random
from typing import Any

from .. import prompt as prompt_module
from .template_contract import get_template_reference_errors
from .types import PromptAssemblyResult
from .xml_cards import build_cards_xml, get_prompt_card_fields, get_sample_cards

DEFAULT_PROMPT_TEMPLATE = """Write a natural, engaging short {{ Genre }} in {{ target_language }} that helps a language learner that knows {{ translation_language }} remember the selected words.
Use the selected words naturally in context instead of forcing them into a list.
Keep the wording clear, the plot coherent, and the language approachable for learners.

Additional constraints:
- Prefer short to medium sentences unless the user instructions say otherwise.
- Make difficult words understandable from context.
- Focus on a memorable situation instead of explaining the word list."""

_CARDS_INTRO = "Here is the list of selected words in XML format:"
_VARIABLES_INTRO = "Additional story directions from selected prompt variables:"


def _jinja_key(name: str) -> str:
    return name.replace(" ", "_")


def _pick_prompt_variable_values(
    config: dict[str, Any],
    *,
    choices: dict[str, str] | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    """Return (template_context, chosen_values_by_display_name)."""
    variables: list[dict] = config.get("prompt_variables", [])
    template_context: dict[str, str] = {}
    chosen_values: dict[str, str] = {}
    selected = choices or {}

    for var in variables:
        name = str(var.get("name", "")).strip()
        values: list[str] = [v for v in var.get("values", []) if v]
        if not name or not values:
            continue

        jinja_key = _jinja_key(name)
        value = selected.get(name, selected.get(jinja_key, random.choice(values)))
        template_context[jinja_key] = value
        chosen_values[name] = value

    tl = config.get("target_language", "")
    if tl:
        template_context["target_language"] = tl
    tr = config.get("translation_language", "")
    if tr:
        template_context["translation_language"] = tr

    return template_context, chosen_values


def _build_variable_block(
    config: dict[str, Any],
    chosen_values: dict[str, str],
) -> str:
    lines = [_VARIABLES_INTRO]

    for var in config.get("prompt_variables", []):
        name = str(var.get("name", "")).strip()
        if not name or not var.get("use_in_prompt", False):
            continue
        value = chosen_values.get(name)
        if value:
            lines.append(f"- {name}: {value}")

    if len(lines) == 1:
        return ""
    return "\n".join(lines)


def build_variable_context(
    config: dict[str, Any],
    *,
    choices: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build top-level template variables from config."""
    context, _chosen_values = _pick_prompt_variable_values(config, choices=choices)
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
    template_context, variable_choices = _pick_prompt_variable_values(config)
    instructions = prompt_module.render_prompt([], prepared_template, extra_context=template_context)
    if instructions is None:
        return None

    fields = get_prompt_card_fields(config)
    cards_xml = build_cards_xml(card_data, fields)
    variable_block = _build_variable_block(config, variable_choices)
    suffix, suffix_changes = plugin.build_suffix(
        card_data,
        config.get("target_language", ""),
        config.get("translation_language", ""),
    )

    prompt = f"{_CARDS_INTRO}\n{cards_xml}\n\n{instructions}"
    if variable_block:
        prompt = f"{prompt}\n\n{variable_block}"
    prompt = f"{prompt}{suffix}"
    return PromptAssemblyResult(
        instructions=instructions,
        cards_xml=cards_xml,
        variable_block=variable_block,
        prompt=prompt,
        variable_choices=variable_choices,
        changes=template_changes + suffix_changes,
    )
