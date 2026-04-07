"""Tests for story_initial_state.py — PURE layer initial state builder."""

import json
from unittest.mock import patch

from anki_short_story.story_initial_state import (
    build_story_initial_state,
    default_initial_state,
)
from anki_short_story.story_service import render_story_prompt


def _sample_cards() -> list[dict]:
    return [
        {"card_id": 1, "word": "Haus", "definition": "house", "sentence": "Das ist ein Haus.", "again_count": 3},
        {"card_id": 2, "word": "Baum", "definition": "tree", "sentence": "", "again_count": 1},
    ]


def _base_config(**overrides) -> dict:
    cfg = {
        "llm": {"provider": "openai", "api_key": "sk-test", "model": "gpt-4"},
        "tts": {"provider": "openai", "openai": {"api_key": "sk-tts"}},
        "card_selection": {"strategy": "most_fails", "days_back": 0, "suspended": "exclude", "limit": 10, "randomize_order": True},
        "card_view_mode": "compact",
        "annotated_mode": False,
        "always_show_hobo_mode": False,
        "tweaks": [{"label": "Shorter", "prompt": "Make it shorter"}],
    }
    cfg.update(overrides)
    return cfg


class TestBuildStoryInitialState:
    """Tests for build_story_initial_state()."""

    def test_normal_mode_returns_valid_json(self):
        config = _base_config()
        result = build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=True,
        )
        state = json.loads(result)
        assert isinstance(state, dict)
        assert "cards" in state
        assert "tweaks" in state
        assert "config" in state
        assert "hobo_mode" in state

    def test_normal_mode_cards_mapped(self):
        config = _base_config()
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert len(result["cards"]) == 2
        assert result["cards"][0]["word"] == "Haus"
        assert result["cards"][1]["sentence"] == ""

    def test_normal_mode_config_subset(self):
        config = _base_config()
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=True,
        ))
        cfg = result["config"]
        assert cfg["card_view_mode"] == "compact"
        assert cfg["clickable_words"] is True
        assert cfg["debug_mode"] is False
        assert cfg["annotated_mode"] is False
        assert cfg["target_language"] == ""
        assert cfg["translation_language"] == ""
        assert cfg["tooltip_trigger"] == "click"
        assert cfg["tts_configured"] is True
        assert cfg["card_selection"]["strategy"] == "most_fails"

    def test_annotated_mode_config_fields_pass_through(self):
        config = _base_config(
            annotated_mode=True,
            target_language="German",
            translation_language="English",
            tooltip_trigger="modifier_hover",
        )
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        cfg = result["config"]
        assert cfg["clickable_words"] is False
        assert cfg["debug_mode"] is False
        assert cfg["annotated_mode"] is True
        assert cfg["target_language"] == "German"
        assert cfg["translation_language"] == "English"
        assert cfg["tooltip_trigger"] == "modifier_hover"

    def test_normal_mode_hobo_inactive(self):
        config = _base_config()
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert result["hobo_mode"]["active"] is False

    def test_normal_mode_includes_tweaks(self):
        config = _base_config()
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert len(result["tweaks"]) == 1
        assert result["tweaks"][0]["label"] == "Shorter"

    @patch("anki_short_story.story_service.render_story_prompt", return_value="Test prompt")
    def test_hobo_mode_no_api_key(self, _mock_render):
        config = _base_config(target_language="German", translation_language="English")
        config["llm"]["api_key"] = ""
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert result["hobo_mode"]["active"] is True
        assert result["hobo_mode"]["reason"] == "no_api_key"
        assert result["hobo_mode"]["prompt"] == "Test prompt"
        assert isinstance(result["hobo_mode"]["provider_urls"], list)

    @patch("anki_short_story.story_service.render_story_prompt", return_value="Test prompt")
    def test_hobo_mode_forced_by_setting(self, _mock_render):
        config = _base_config(always_show_hobo_mode=True, target_language="German", translation_language="English")
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert result["hobo_mode"]["active"] is True
        assert result["hobo_mode"]["reason"] == "forced_by_setting"

    @patch("anki_short_story.hobo_mode.generate_provider_urls", return_value=[])
    @patch("anki_short_story.hobo_mode.is_prompt_too_long", return_value=(False, 0))
    def test_hobo_mode_prompt_uses_shared_variable_block(self, _mock_too_long, _mock_urls):
        config = _base_config(always_show_hobo_mode=True, target_language="German", translation_language="English")
        config["llm"]["prompt_template"] = "Keep it centered on {{ Main_Subject }}."
        config["prompt_variables"] = [
            {"name": "Main Subject", "values": ["a missed meeting"], "use_in_prompt": True},
            {"name": "Vibe", "values": ["calm"], "use_in_prompt": False},
        ]

        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))

        prompt = result["hobo_mode"]["prompt"]
        assert "Keep it centered on a missed meeting." in prompt
        assert "Additional story directions from selected prompt variables:" in prompt
        assert "- Main Subject: a missed meeting" in prompt
        assert "- Vibe: calm" not in prompt

        expected_prompt = render_story_prompt(
            _sample_cards(),
            "Keep it centered on {{ Main_Subject }}.",
            config=config,
        )
        assert prompt == expected_prompt

    def test_hobo_mode_missing_languages_returns_actionable_prompt(self):
        config = _base_config(always_show_hobo_mode=True, target_language="", translation_language="English")
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))

        assert "Settings -> Prompt" in result["hobo_mode"]["prompt"]
        assert result["hobo_mode"]["provider_urls"] == []
        assert result["hobo_mode"]["prompt_too_long"] is False
        assert result["hobo_mode"]["prompt_length"] == 0

    @patch("anki_short_story.story_service.render_story_prompt", return_value="Test prompt")
    def test_hobo_mode_no_tweaks(self, _mock_render):
        config = _base_config()
        config["llm"]["api_key"] = ""
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert result["tweaks"] == []

    def test_empty_cards(self):
        config = _base_config()
        result = json.loads(build_story_initial_state(
            cards=[], config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert result["cards"] == []

    def test_unmapped_note_types_passed_through(self):
        config = _base_config()
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=["Basic", "Cloze"], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert result["unmapped_note_types"] == ["Basic", "Cloze"]

    def test_dark_mode_flag(self):
        config = _base_config()
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=True, fsrs_enabled=False,
        ))
        assert result["is_dark_mode"] is True

    def test_fsrs_enabled_flag(self):
        config = _base_config()
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=True,
        ))
        assert result["fsrs_enabled"] is True

    def test_version_present(self):
        config = _base_config()
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert "version" in result
        assert isinstance(result["version"], str)

    def test_tts_not_configured_when_no_key(self):
        config = _base_config()
        config["tts"] = {"provider": "openai", "openai": {"api_key": ""}}
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert result["config"]["tts_configured"] is False

    def test_detailed_view_mode(self):
        config = _base_config(card_view_mode="detailed")
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert result["config"]["card_view_mode"] == "detailed"

    def test_debug_mode_uses_debug_logging_config(self):
        config = _base_config(debug_logging=True)
        result = json.loads(build_story_initial_state(
            cards=_sample_cards(), config=config,
            unmapped_note_types=[], is_dark_mode=False, fsrs_enabled=False,
        ))
        assert result["config"]["debug_mode"] is True


class TestDefaultInitialState:
    """Tests for default_initial_state() fallback."""

    def test_returns_all_required_keys(self):
        state = default_initial_state()
        for key in ("cards", "tweaks", "config", "hobo_mode", "fsrs_enabled",
                     "unmapped_note_types", "is_dark_mode", "version"):
            assert key in state

    def test_passes_through_dark_mode_and_version(self):
        state = default_initial_state(is_dark_mode=True, version="1.2.3")
        assert state["is_dark_mode"] is True
        assert state["version"] == "1.2.3"

    def test_hobo_mode_inactive(self):
        state = default_initial_state()
        assert state["hobo_mode"]["active"] is False

    def test_default_config_includes_debug_mode(self):
        state = default_initial_state()
        assert state["config"]["debug_mode"] is False

    def test_config_has_card_selection(self):
        state = default_initial_state()
        assert state["config"]["card_selection"]["strategy"] == "most_fails"
        assert state["config"]["card_selection"]["limit"] == 10

    def test_default_config_includes_annotated_fields(self):
        state = default_initial_state()
        assert state["config"]["annotated_mode"] is False
        assert state["config"]["target_language"] == ""
        assert state["config"]["translation_language"] == ""
        assert state["config"]["tooltip_trigger"] == "click"
