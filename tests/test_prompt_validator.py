"""Tests for prompt template validation."""

from anki_short_story.problematic_cards import CARD_FIELDS
from anki_short_story.prompt_validator import validate_template
from anki_short_story.settings.ai_tab import DEFAULT_TEMPLATE


class TestSyntaxErrors:
    """Templates with Jinja2 syntax errors should return valid=False."""

    def test_missing_endfor(self) -> None:
        result = validate_template("{% for card in cards %}{{ card.word }}")
        assert result.valid is False
        assert result.error_message is not None
        assert "endfor" in result.error_message.lower() or "expected" in result.error_message.lower()

    def test_bad_expression(self) -> None:
        result = validate_template("{{ card. }}")
        assert result.valid is False
        assert result.error_message is not None

    def test_unclosed_block(self) -> None:
        result = validate_template("{% if True %}")
        assert result.valid is False

    def test_line_number_reported(self) -> None:
        template = "line1\nline2\n{% for card in cards %}"
        result = validate_template(template)
        assert result.valid is False
        assert result.error_line is not None
        assert result.error_line >= 3


class TestVariableWarnings:
    """Unknown variables should produce warnings but valid=True."""

    def test_unknown_card_field(self) -> None:
        template = "{% for card in cards %}{{ card.translation }}{% endfor %}"
        result = validate_template(template)
        assert result.valid is True
        assert len(result.warnings) > 0
        assert "translation" in result.warnings[0]

    def test_known_fields_pass_clean(self) -> None:
        template = "{% for card in cards %}{{ card.word }} {{ card.definition }} {{ card.sentence }} {{ card.again_count }} {{ card.card_id }}{% endfor %}"
        result = validate_template(template)
        assert result.valid is True
        assert result.warnings == []

    def test_top_level_unknown_variable(self) -> None:
        template = "{{ foo }}"
        result = validate_template(template)
        assert result.valid is True
        assert len(result.warnings) > 0
        assert "foo" in result.warnings[0]


class TestValidTemplates:
    """Valid templates should return valid=True with no warnings."""

    def test_empty_template(self) -> None:
        result = validate_template("")
        assert result.valid is True
        assert result.warnings == []

    def test_plain_text(self) -> None:
        result = validate_template("Just some text, no Jinja2.")
        assert result.valid is True
        assert result.warnings == []

    def test_loop_with_word(self) -> None:
        template = "{% for card in cards %}{{ card.word }}{% endfor %}"
        result = validate_template(template)
        assert result.valid is True
        assert result.warnings == []

    def test_loop_last(self) -> None:
        template = "{% for card in cards %}{{ card.word }}{% if not loop.last %}, {% endif %}{% endfor %}"
        result = validate_template(template)
        assert result.valid is True
        assert result.warnings == []

    def test_loop_index(self) -> None:
        template = "{% for card in cards %}{{ loop.index }}. {{ card.word }}{% endfor %}"
        result = validate_template(template)
        assert result.valid is True
        assert result.warnings == []

    def test_default_template_validates(self) -> None:
        result = validate_template(DEFAULT_TEMPLATE)
        assert result.valid is True
        assert result.warnings == []


class TestCustomKnownFields:
    """The known_fields parameter should be respected."""

    def test_custom_field_accepted(self) -> None:
        custom = frozenset({"word", "translation"})
        template = "{% for card in cards %}{{ card.translation }}{% endfor %}"
        result = validate_template(template, known_fields=custom)
        assert result.valid is True
        assert result.warnings == []

    def test_custom_field_missing_warns(self) -> None:
        custom = frozenset({"word"})
        template = "{% for card in cards %}{{ card.definition }}{% endfor %}"
        result = validate_template(template, known_fields=custom)
        assert result.valid is True
        assert len(result.warnings) > 0


class TestCardFields:
    """CARD_FIELDS should contain the expected fields."""

    def test_all_expected_fields(self) -> None:
        assert CARD_FIELDS == {"word", "definition", "sentence", "again_count", "card_id"}


class TestPromptVariableNames:
    """validate_template() with prompt_variable_names treats each name as a known top-level variable."""

    def test_defined_variable_is_valid_no_warnings(self) -> None:
        template = "{{ Genre }} story with {% for card in cards %}{{ card.word }}{% endfor %}"
        result = validate_template(template, prompt_variable_names=frozenset({"Genre"}))
        assert result.valid is True
        assert result.warnings == []

    def test_undefined_variable_produces_warning(self) -> None:
        template = "{{ Unknown }} something"
        result = validate_template(template, prompt_variable_names=frozenset({"Genre"}))
        assert result.valid is True
        assert len(result.warnings) > 0
        assert "Unknown" in result.warnings[0]

    def test_multiple_variables_all_valid(self) -> None:
        template = "{{ Genre }} {{ Protagonist }} {% for card in cards %}{{ card.word }}{% endfor %}"
        result = validate_template(template, prompt_variable_names=frozenset({"Genre", "Protagonist"}))
        assert result.valid is True
        assert result.warnings == []

    def test_variable_named_card_blocked(self) -> None:
        """Variable named 'card' is reserved (Jinja2 loop variable) and should be blocked with an error."""
        result = validate_template("{{ card }}", prompt_variable_names=frozenset({"card"}))
        assert result.valid is False
        assert result.error_message is not None
        assert "card" in result.error_message.lower()

    def test_no_variable_names_default_behavior(self) -> None:
        """Without prompt_variable_names, unknown top-level variables produce warnings as before."""
        template = "{{ Mood }} text"
        result = validate_template(template)
        assert result.valid is True
        assert len(result.warnings) > 0
