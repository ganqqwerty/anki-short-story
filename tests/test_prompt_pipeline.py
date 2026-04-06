"""Tests for the shared prompt pipeline."""

from __future__ import annotations

import logging
from unittest.mock import patch

from anki_short_story.prompt_pipeline import annotated_mode, normal_mode
from anki_short_story.prompt_pipeline.core import (
    assemble_preview_prompt,
    assemble_story_prompt,
)
from anki_short_story.prompt_pipeline.xml_cards import (
    build_cards_xml,
    get_prompt_card_fields,
)


def test_build_cards_xml_includes_selected_fields_and_escapes() -> None:
    cards_xml = build_cards_xml(
        [
            {
                "card_id": 7,
                "word": "Haus & Hof",
                "definition": "home <place>",
                "sentence": "Das ist ein Haus.",
                "again_count": "2",
            }
        ],
        ["word", "definition"],
    )

    assert "<card_id>7</card_id>" in cards_xml
    assert "<word>Haus &amp; Hof</word>" in cards_xml
    assert "<definition>home &lt;place&gt;</definition>" in cards_xml
    assert "<sentence>" not in cards_xml
    assert "<again_count>" not in cards_xml


def test_build_cards_xml_always_includes_card_id_first() -> None:
    cards_xml = build_cards_xml(
        [{"card_id": 11, "definition": "house"}],
        ["definition"],
    )

    assert "    <card_id>11</card_id>\n    <definition>house</definition>" in cards_xml
    assert cards_xml.count("<card_id>11</card_id>") == 1
    assert "<word>" not in cards_xml


def test_build_cards_xml_raises_when_card_id_is_missing() -> None:
    try:
        build_cards_xml([{"word": "Haus"}], ["word"])
    except ValueError as exc:
        assert "card_id" in str(exc)
    else:
        raise AssertionError("Expected build_cards_xml() to raise for missing card_id")


def test_build_cards_xml_raises_when_card_id_is_not_an_int() -> None:
    try:
        build_cards_xml([{"card_id": "11", "word": "Haus"}], ["word"])
    except ValueError as exc:
        assert "card_id" in str(exc)
    else:
        raise AssertionError("Expected build_cards_xml() to raise for non-integer card_id")


def test_get_prompt_card_fields_falls_back_to_defaults() -> None:
    fields = get_prompt_card_fields({"llm": {"prompt_card_fields": ["bogus"]}})
    assert fields == ["word", "sentence"]


@patch("anki_short_story.prompt.render_prompt")
def test_assemble_story_prompt_orders_xml_before_instructions(mock_render) -> None:
    mock_render.return_value = "Rendered instructions"

    assembled = assemble_story_prompt(
        [{"card_id": 1, "word": "apple", "sentence": "Eat an apple.", "definition": "fruit", "again_count": "3"}],
        {
            "llm": {
                "prompt_template": "Write a vivid story.",
                "prompt_card_fields": ["word", "sentence"],
            }
        },
        normal_mode,
    )

    assert assembled is not None
    assert assembled.prompt.startswith("Here is the list of selected words in XML format:\n<cards>")
    assert "<card_id>1</card_id>" in assembled.prompt
    assert "<word>apple</word>" in assembled.prompt
    assert "<sentence>Eat an apple.</sentence>" in assembled.prompt
    assert assembled.prompt.endswith("Rendered instructions")
    assert assembled.variable_block == ""
    assert assembled.changes == []


@patch("anki_short_story.prompt.render_prompt")
def test_assemble_story_prompt_rejects_legacy_card_references(mock_render) -> None:
    mock_render.return_value = "should not be used"

    assembled = assemble_story_prompt(
        [{"card_id": 1, "word": "apple"}],
        {"llm": {"prompt_template": "{% for card in cards %}{{ card.word }}{% endfor %}"}},
        normal_mode,
    )

    assert assembled is None


@patch("anki_short_story.prompt.render_prompt")
def test_assemble_preview_prompt_appends_annotated_suffix(mock_render) -> None:
    mock_render.return_value = "Use a gentle tone in German."

    assembled = assemble_preview_prompt(
        "Use {{ target_language }} naturally.",
        {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {"prompt_card_fields": ["word"]},
        },
        annotated_mode,
    )

    assert assembled is not None
    assert assembled.prompt.startswith("Here is the list of selected words in XML format:\n<cards>")
    assert "<card_id>101</card_id>" in assembled.prompt
    assert "SYSTEM ANNOTATED MODE REQUIREMENTS" in assembled.prompt
    assert "Selected cards with authoritative ids" not in assembled.prompt
    assert "German" in assembled.prompt
    assert "English" in assembled.prompt


@patch("anki_short_story.prompt.render_prompt")
def test_assemble_story_prompt_annotated_respects_selected_fields(mock_render) -> None:
    mock_render.return_value = "Rendered instructions"

    assembled = assemble_story_prompt(
        [
            {
                "card_id": 1,
                "word": "Haus",
                "sentence": "Das ist ein Haus.",
                "definition": "house",
                "again_count": "3",
            }
        ],
        {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {
                "prompt_template": "Write a calm story.",
                "prompt_card_fields": ["definition"],
            },
        },
        annotated_mode,
    )

    assert assembled is not None
    assert "<card_id>1</card_id>" in assembled.prompt
    assert "<definition>house</definition>" in assembled.prompt
    assert "<word>Haus</word>" not in assembled.prompt
    assert "<sentence>Das ist ein Haus.</sentence>" not in assembled.prompt
    assert "SYSTEM ANNOTATED MODE REQUIREMENTS" in assembled.prompt
    assert "Selected cards with authoritative ids" not in assembled.prompt


@patch("anki_short_story.prompt.render_prompt")
def test_assemble_preview_prompt_normal_has_no_annotated_suffix(mock_render) -> None:
    mock_render.return_value = "Keep it light."

    assembled = assemble_preview_prompt(
        "Keep it light.",
        {"llm": {"prompt_card_fields": ["word"]}},
        normal_mode,
    )

    assert assembled is not None
    assert "<cards>" in assembled.prompt
    assert "<card_id>101</card_id>" in assembled.prompt
    assert "SYSTEM ANNOTATED MODE REQUIREMENTS" not in assembled.prompt


def test_assemble_story_prompt_normal_includes_language_context() -> None:
    assembled = assemble_story_prompt(
        [{"card_id": 1, "word": "apple"}],
        {
            "target_language": "German",
            "translation_language": "English",
            "llm": {"prompt_template": "Write in {{ target_language }} and translate into {{ translation_language }}."},
        },
        normal_mode,
    )

    assert assembled is not None
    assert assembled.instructions == "Write in German and translate into English."


def test_assemble_story_prompt_appends_only_active_variables_after_instructions() -> None:
    assembled = assemble_story_prompt(
        [{"card_id": 1, "word": "apple", "sentence": "Eat an apple.", "definition": "fruit", "again_count": "3"}],
        {
            "llm": {
                "prompt_template": "Write a {{ Story_Genre }} with a {{ Vibe }} tone.",
                "prompt_card_fields": ["word"],
            },
            "prompt_variables": [
                {"name": "Story Genre", "values": ["fairy tale"], "use_in_prompt": True},
                {"name": "Vibe", "values": ["cozy"], "use_in_prompt": False},
            ],
        },
        normal_mode,
    )

    assert assembled is not None
    assert assembled.instructions == "Write a fairy tale with a cozy tone."
    assert assembled.variable_choices == {
        "Story Genre": "fairy tale",
        "Vibe": "cozy",
    }
    assert assembled.variable_block == (
        "Additional story directions from selected prompt variables:\n"
        "- Story Genre: fairy tale"
    )
    assert assembled.prompt.endswith(
        "Write a fairy tale with a cozy tone.\n\n"
        "Additional story directions from selected prompt variables:\n"
        "- Story Genre: fairy tale"
    )


def test_assemble_story_prompt_uses_same_chosen_values_in_jinja_and_variable_block() -> None:
    assembled = assemble_story_prompt(
        [{"card_id": 1, "word": "apple"}],
        {
            "llm": {"prompt_template": "Genre={{ Story_Genre }}"},
            "prompt_variables": [
                {"name": "Story Genre", "values": ["mystery"], "use_in_prompt": True},
            ],
        },
        normal_mode,
    )

    assert assembled is not None
    assert assembled.instructions == "Genre=mystery"
    assert assembled.variable_choices == {"Story Genre": "mystery"}
    assert "- Story Genre: mystery" in assembled.variable_block


def test_assemble_story_prompt_skips_variable_block_when_no_variables_are_active() -> None:
    assembled = assemble_story_prompt(
        [{"card_id": 1, "word": "apple"}],
        {
            "llm": {"prompt_template": "Keep it simple."},
            "prompt_variables": [
                {"name": "Story Genre", "values": ["mystery"], "use_in_prompt": False},
            ],
        },
        normal_mode,
    )

    assert assembled is not None
    assert assembled.variable_block == ""
    assert "Additional story directions from selected prompt variables:" not in assembled.prompt


def test_normal_mode_has_no_suffix() -> None:
    assert normal_mode.build_suffix() == ("", [])


def test_annotated_mode_process_response_returns_story_and_card_map() -> None:
    content = (
        '{"paragraphs":[{"sentences":[{"original":"Haus.","translation":"House.",'
        '"tokens":[{"word":"Haus","pos":"NOUN","translation":"house","lemma":"Haus","ipa":null,'
        '"group":null,"card_id":1,"space_after":false},{"word":".","pos":"PUNCT","translation":null,'
        '"lemma":null,"ipa":null,"group":null,"card_id":null,"space_after":false}],"groups":[]}]}]}'
    )
    logger = logging.getLogger("test")

    story, prompt, error, truncated, story_data, card_map = annotated_mode.process_annotated_response(
        content,
        "prompt text",
        False,
        [{"card_id": 1, "word": "Haus", "definition": "house", "sentence": "Das ist ein Haus."}],
        logger,
    )

    assert story == "Haus."
    assert prompt == "prompt text"
    assert error is None
    assert truncated is False
    assert story_data is not None
    assert card_map is not None
    assert card_map[1]["word"] == "Haus"


def test_extract_visible_cards_from_conversation_reads_hidden_metadata() -> None:
    logger = logging.getLogger("test")

    visible_cards = annotated_mode.extract_visible_cards_from_conversation(
        [
            {
                "role": "user",
                "content": "prompt",
                "visible_cards": [
                    {
                        "card_id": 1,
                        "word": "Haus",
                        "definition": "house",
                        "sentence": "Das ist ein Haus.",
                    }
                ],
            }
        ],
        logger,
    )

    assert visible_cards == [
        {
            "card_id": 1,
            "word": "Haus",
            "definition": "house",
            "sentence": "Das ist ein Haus.",
        }
    ]
