"""Prompt template validation using Jinja2."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from jinja2 import TemplateSyntaxError, UndefinedError
from jinja2.sandbox import SandboxedEnvironment

from .prompt_pipeline.core import DEFAULT_PROMPT_TEMPLATE
from .prompt_pipeline.template_contract import (
    get_reserved_prompt_variable_error,
    get_template_reference_errors,
)

logger = logging.getLogger(__name__)

DEFAULT_TEMPLATE = DEFAULT_PROMPT_TEMPLATE


@dataclass
class ValidationResult:
    """Result of template validation."""
    valid: bool
    error_message: str | None = None
    error_line: int | None = None
    warnings: list[str] = field(default_factory=list)


def validate_template(
    template_str: str,
    known_fields: frozenset[str] = frozenset(),
    prompt_variable_names: frozenset[str] = frozenset(),
    annotated_mode: bool = False,
) -> ValidationResult:
    """Validate a Jinja2 prompt template.

    Two-step validation:
    1. Syntax check — parse the template for syntax errors.
    2. Variable check — render with sample data using StrictUndefined to catch
       unknown variables (reported as warnings, not errors).

    Args:
        template_str: The Jinja2 template string to validate.
        known_fields: Kept for compatibility with older tests; unused in the
            instruction-only prompt contract.
        prompt_variable_names: Set of user-defined variable names. Each name is
            injected into the Jinja2 context as a top-level variable so templates
            like ``{{ Genre }}`` validate without warnings.
        annotated_mode: Kept for API compatibility; language variables are
            available in all prompt modes.

    Returns:
        ValidationResult with valid=True/False, optional error info, and warnings.
    """
    logger.debug("validate_template: template_length=%d", len(template_str))
    if known_fields:
        logger.debug(
            "validate_template: ignoring %d legacy known_fields entries",
            len(known_fields),
        )

    reserved_error = get_reserved_prompt_variable_error(prompt_variable_names)
    if reserved_error is not None:
        return ValidationResult(
            valid=False,
            error_message=reserved_error,
        )

    env = SandboxedEnvironment()

    # Step 1: Syntax check
    try:
        env.parse(template_str)
    except TemplateSyntaxError as e:
        logger.debug("validate_template: invalid syntax at line %s", e.lineno)
        return ValidationResult(
            valid=False,
            error_message=e.message,
            error_line=e.lineno,
        )

    forbidden_reference_errors = get_template_reference_errors(template_str)
    if forbidden_reference_errors:
        return ValidationResult(
            valid=False,
            error_message=forbidden_reference_errors[0],
        )

    # Step 2: Variable check — render with sample data + StrictUndefined
    from jinja2 import StrictUndefined

    strict_env = SandboxedEnvironment(undefined=StrictUndefined)

    # Build context: one sample value per user-defined variable.
    # Normalize display names to valid Jinja2 identifiers (spaces → underscores)
    # so that variable "Target Audience" maps to {{ Target_Audience }} in templates.
    context: dict[str, str] = {}
    for var_name in prompt_variable_names:
        jinja_key = var_name.replace(" ", "_")
        context[jinja_key] = "sample"
    del annotated_mode
    context["target_language"] = "German"
    context["translation_language"] = "English"

    try:
        template = strict_env.from_string(template_str)
        template.render(**context)
    except UndefinedError as e:
        logger.debug("validate_template: valid with %d warning(s)", 1)
        return ValidationResult(
            valid=True,
            warnings=[str(e)],
        )

    logger.debug("validate_template: valid, no warnings")
    return ValidationResult(valid=True)
