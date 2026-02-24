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

# Default prompt template shipped with the add-on.
# Exposed here (a PURE module) so both the settings UI initial-state builder
# and the test suite can import it without pulling in any Qt/Anki dependencies.
DEFAULT_TEMPLATE = (
    "Please create a short story with the words I need to learn in German.\n"
    "I will give you a list of words, and in brackets, there will be a context in which I encountered them. I give the\n"
    "context so that you understand, in which meaning the word has been used.\n"
    "The order, in which the words occur in text is not important: so plot is first and foremost priority.\n"
    "The story should include 3 paragraphs of text an maybe a small dialog fragment. \n"
    "You can use the words I given in multiple places, or you can omit some of them if they don't fit to the story.\n"
    "You can use the form of the word or turn the adjective into verb or noun or vise versa.\n"
    "If you do that, please write in the brackets the form I have given too.\n"
    "There should be a conflict in the story that stems from characters.\n"
    "It's possible that the words I will give will have some kind of markup - do not include this markup into the story.\n"
    "The story should be written using easy language and grammar.  \n\n"
    "The separator is |||.\n"
    "Here is the list of the words in the context I encountered them:\n"
    "{% for card in cards %}{{ card.word }} ({{ card.sentence }})"
    "{% if not loop.last %} ||| {% endif %}{% endfor %}"
)


@dataclass
class ValidationResult:
    """Result of template validation."""
    valid: bool
    error_message: Union[str, None] = None
    error_line: Union[int, None] = None
    warnings: list[str] = field(default_factory=list)


_RESERVED_VARIABLE_NAMES = frozenset({"card"})


def validate_template(
    template_str: str,
    known_fields: frozenset[str] = CARD_FIELDS,
    prompt_variable_names: frozenset[str] = frozenset(),
) -> ValidationResult:
    """Validate a Jinja2 prompt template.

    Two-step validation:
    1. Syntax check — parse the template for syntax errors.
    2. Variable check — render with sample data using StrictUndefined to catch
       unknown variables (reported as warnings, not errors).

    Args:
        template_str: The Jinja2 template string to validate.
        known_fields: Set of known card field names.
        prompt_variable_names: Set of user-defined variable names. Each name is
            injected into the Jinja2 context as a top-level variable so templates
            like ``{{ Genre }}`` validate without warnings. Names in
            ``_RESERVED_VARIABLE_NAMES`` (e.g. ``"card"``) are blocked.

    Returns:
        ValidationResult with valid=True/False, optional error info, and warnings.
    """
    logger.debug("validate_template: template_length=%d", len(template_str))

    # Pre-flight: reject reserved variable names
    reserved = prompt_variable_names & _RESERVED_VARIABLE_NAMES
    if reserved:
        name = next(iter(reserved))
        return ValidationResult(
            valid=False,
            error_message=f'"{name}" is a reserved Jinja2 loop variable and cannot be used as a variable name.',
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

    # Step 2: Variable check — render with sample data + StrictUndefined
    from jinja2 import StrictUndefined

    strict_env = SandboxedEnvironment(undefined=StrictUndefined)
    sample_card = dict.fromkeys(known_fields, "sample")
    sample_data = [sample_card, sample_card]  # Two cards so loop.last works

    # Build context: cards + one sample value per user-defined variable.
    # Normalize display names to valid Jinja2 identifiers (spaces → underscores)
    # so that variable "Target Audience" maps to {{ Target_Audience }} in templates.
    context: dict = {"cards": sample_data}
    for var_name in prompt_variable_names:
        jinja_key = var_name.replace(" ", "_")
        context[jinja_key] = "sample"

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
