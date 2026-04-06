"""Tests for instruction-only prompt template validation."""

from anki_short_story.prompt_validator import DEFAULT_TEMPLATE, validate_template


class TestSyntaxErrors:
    """Templates with Jinja2 syntax errors should return valid=False."""

    def test_bad_expression(self) -> None:
        result = validate_template("{{ Genre. }}")
        assert result.valid is False
        assert result.error_message is not None

    def test_unclosed_block(self) -> None:
        result = validate_template("{% if True %}")
        assert result.valid is False

    def test_line_number_reported(self) -> None:
        template = "line1\nline2\n{% if True %}"
        result = validate_template(template)
        assert result.valid is False
        assert result.error_line is not None
        assert result.error_line >= 3


class TestForbiddenCardReferences:
    """Card-template references are rejected outright."""

    def test_cards_reference_is_invalid(self) -> None:
        result = validate_template("{% for card in cards %}{{ card.word }}{% endfor %}")
        assert result.valid is False
        assert "cards" in (result.error_message or "")

    def test_card_reference_is_invalid(self) -> None:
        result = validate_template("{{ card }}")
        assert result.valid is False
        assert "card" in (result.error_message or "")

    def test_cards_block_reference_is_invalid(self) -> None:
        result = validate_template("{{ cards_block }}")
        assert result.valid is False
        assert "cards_block" in (result.error_message or "")


class TestValidTemplates:
    """Valid templates should return valid=True with no warnings."""

    def test_empty_template(self) -> None:
        result = validate_template("")
        assert result.valid is True
        assert result.warnings == []

    def test_plain_text(self) -> None:
        result = validate_template("Just write a clear story.")
        assert result.valid is True
        assert result.warnings == []

    def test_default_template_validates(self) -> None:
        result = validate_template(DEFAULT_TEMPLATE, prompt_variable_names=frozenset({"Genre"}))
        assert result.valid is True
        assert result.warnings == []


class TestVariableWarnings:
    """Unknown variables should produce warnings but valid=True."""

    def test_top_level_unknown_variable(self) -> None:
        result = validate_template("{{ foo }}")
        assert result.valid is True
        assert len(result.warnings) > 0
        assert "foo" in result.warnings[0]

    def test_defined_variable_is_valid_no_warnings(self) -> None:
        template = "{{ Genre }} story"
        result = validate_template(template, prompt_variable_names=frozenset({"Genre"}))
        assert result.valid is True
        assert result.warnings == []

    def test_multiple_variables_all_valid(self) -> None:
        template = "{{ Genre }} {{ Protagonist }}"
        result = validate_template(template, prompt_variable_names=frozenset({"Genre", "Protagonist"}))
        assert result.valid is True
        assert result.warnings == []

    def test_language_variables_are_allowed_in_all_modes(self) -> None:
        template = "Write the story in {{ target_language }} and gloss it in {{ translation_language }}."
        result = validate_template(template, annotated_mode=False)
        assert result.valid is True
        assert result.warnings == []


class TestReservedPromptVariableNames:
    """Prompt variable names must not collide with removed card names."""

    def test_variable_named_card_blocked(self) -> None:
        result = validate_template("{{ Genre }}", prompt_variable_names=frozenset({"card"}))
        assert result.valid is False
        assert "reserved" in (result.error_message or "").lower()

    def test_variable_named_cards_blocked(self) -> None:
        result = validate_template("{{ Genre }}", prompt_variable_names=frozenset({"cards"}))
        assert result.valid is False
        assert "reserved" in (result.error_message or "").lower()

    def test_variable_named_cards_block_blocked(self) -> None:
        result = validate_template("{{ Genre }}", prompt_variable_names=frozenset({"cards_block"}))
        assert result.valid is False
        assert "reserved" in (result.error_message or "").lower()
