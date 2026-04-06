"""Template contract helpers for instruction-only prompt templates."""

from __future__ import annotations

from jinja2 import TemplateSyntaxError, meta
from jinja2.sandbox import SandboxedEnvironment

FORBIDDEN_TEMPLATE_REFERENCES = frozenset({"cards", "card", "cards_block"})
RESERVED_PROMPT_VARIABLE_NAMES = frozenset({"card", "cards", "cards_block"})

_sandbox = SandboxedEnvironment()


def get_template_reference_errors(template_str: str) -> list[str]:
    """Return explicit errors for forbidden template references."""
    try:
        parsed = _sandbox.parse(template_str)
    except TemplateSyntaxError:
        return []
    undeclared = meta.find_undeclared_variables(parsed)
    hits = sorted(name for name in undeclared if name in FORBIDDEN_TEMPLATE_REFERENCES)
    return [
        f'"{name}" is no longer available in prompt templates. Cards are inserted automatically by the app.'
        for name in hits
    ]


def get_reserved_prompt_variable_error(prompt_variable_names: frozenset[str]) -> str | None:
    """Return an error for reserved prompt variable names, if any."""
    reserved = prompt_variable_names & RESERVED_PROMPT_VARIABLE_NAMES
    if not reserved:
        return None
    name = next(iter(sorted(reserved)))
    return f'"{name}" is reserved because cards are inserted automatically by the app.'
