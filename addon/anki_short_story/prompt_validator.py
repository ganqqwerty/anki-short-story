"""Prompt template validation using Jinja2.

Validates Jinja2 templates for syntax errors and unknown variables.
Pure module — no aqt/anki imports.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Union

from jinja2 import TemplateSyntaxError, UndefinedError
from jinja2.sandbox import SandboxedEnvironment

from .problematic_cards import CARD_FIELDS

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of template validation."""
    valid: bool
    error_message: Union[str, None] = None
    error_line: Union[int, None] = None
    warnings: list[str] = field(default_factory=list)


def validate_template(
    template_str: str,
    known_fields: frozenset[str] = CARD_FIELDS,
) -> ValidationResult:
    """Validate a Jinja2 prompt template.

    Two-step validation:
    1. Syntax check — parse the template for syntax errors.
    2. Variable check — render with sample data using StrictUndefined to catch
       unknown variables (reported as warnings, not errors).

    Args:
        template_str: The Jinja2 template string to validate.
        known_fields: Set of known card field names.

    Returns:
        ValidationResult with valid=True/False, optional error info, and warnings.
    """
    logger.debug("validate_template: template_length=%d", len(template_str))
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

    # Step 2: Variable check — render with sample data + StrictUndefined
    from jinja2 import StrictUndefined

    strict_env = SandboxedEnvironment(undefined=StrictUndefined)
    sample_card = dict.fromkeys(known_fields, "sample")
    sample_data = [sample_card, sample_card]  # Two cards so loop.last works

    try:
        template = strict_env.from_string(template_str)
        template.render(cards=sample_data)
    except UndefinedError as e:
        logger.debug("validate_template: valid with %d warning(s)", 1)
        return ValidationResult(
            valid=True,
            warnings=[str(e)],
        )

    logger.debug("validate_template: valid, no warnings")
    return ValidationResult(valid=True)
