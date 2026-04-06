"""Test that correct defaults are used when settings are missing.

When config keys are missing (e.g., new settings added but user hasn't
updated config.json yet), the code should use sensible defaults.
"""

from unittest.mock import MagicMock, patch

from anki_short_story.errors import LLMResult
from anki_short_story.story_service import generate_story


def _with_languages(config: dict) -> dict:
    return {
        "target_language": "German",
        "translation_language": "English",
        **config,
    }


def _ok_llm_result():
    return LLMResult(content="story", error=None)


class TestSettingsDefaults:
    """Test default values when config keys are missing."""

    _CARD_DATA = [
        {"card_id": 1, "word": "test", "definition": "a test", "sentence": "run a test", "again_count": "1"}
    ]

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_missing_card_selection_uses_defaults(self, mock_extract, mock_render, mock_llm):
        """When card_selection is missing, should use default values."""
        mock_extract.return_value = ([{"card_id": 1, "word": "test"}], [])
        mock_render.return_value = "prompt"
        mock_llm.return_value = _ok_llm_result()

        # Config with no card_selection section
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        col = MagicMock()

        generate_story(col, config, deck_id=42)

        # Should use defaults: strategy=most_fails, days_back=0, suspended=exclude
        mock_extract.assert_called_once()
        call_kwargs = mock_extract.call_args[1]
        assert call_kwargs["strategy"] == "most_fails"
        assert call_kwargs["days_back"] == 0
        assert call_kwargs["suspended"] == "exclude"

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_missing_randomize_order_defaults_to_false(self, mock_render, mock_llm):
        """When randomize_order is missing, should preserve card order."""
        mock_render.return_value = "prompt"
        captured: dict = {}

        def _capture(prompt, _llm_config):
            captured["prompt"] = prompt
            return _ok_llm_result()

        mock_llm.side_effect = _capture

        card_data = [{"card_id": i, "word": f"w{i}", "definition": "", "sentence": "", "again_count": "1"}
                     for i in range(10)]

        # Config with no randomize_order
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        col = MagicMock()

        generate_story(col, config, card_data=list(card_data))

        # Order should be preserved (default behavior)
        words = [
            line.strip()[6:-7]
            for line in captured["prompt"].split("<cards>", 1)[1].split("</cards>", 1)[0].splitlines()
            if "<word>" in line
        ]
        assert words == [f"w{i}" for i in range(10)]

    @patch("anki_short_story.llm._call_openai")
    def test_missing_llm_provider_defaults_to_openai(self, mock_openai):
        """When llm.provider is missing, should default to 'openai'."""
        from anki_short_story.llm import call_llm_v2

        mock_openai.return_value = ("story", None, False)

        # Config with no provider specified
        config = {"api_key": "sk-test", "model": "gpt-4o", "max_tokens": 1000}
        messages = [{"role": "user", "content": "test"}]

        call_llm_v2(messages, config)

        # Should call OpenAI by default
        mock_openai.assert_called_once()

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_missing_strategy_defaults_to_most_fails(self, mock_extract, mock_render, mock_llm):
        """When card_selection.strategy is missing, should default to 'most_fails'."""
        mock_extract.return_value = ([{"card_id": 1, "word": "test"}], [])
        mock_render.return_value = "prompt"
        mock_llm.return_value = _ok_llm_result()

        # Config with card_selection but no strategy
        config = _with_languages({
            "llm": {"api_key": "sk-test"},
            "card_selection": {"limit": 10, "days_back": 0},
        })
        col = MagicMock()

        generate_story(col, config, deck_id=42)

        mock_extract.assert_called_once()
        assert mock_extract.call_args[1]["strategy"] == "most_fails"

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_missing_days_back_defaults_to_zero(self, mock_extract, mock_render, mock_llm):
        """When card_selection.days_back is missing, should default to 0 (today only)."""
        mock_extract.return_value = ([{"card_id": 1, "word": "test"}], [])
        mock_render.return_value = "prompt"
        mock_llm.return_value = _ok_llm_result()

        # Config with card_selection but no days_back
        config = _with_languages({
            "llm": {"api_key": "sk-test"},
            "card_selection": {"limit": 10, "strategy": "most_fails"},
        })
        col = MagicMock()

        generate_story(col, config, deck_id=42)

        mock_extract.assert_called_once()
        assert mock_extract.call_args[1]["days_back"] == 0

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_missing_suspended_defaults_to_exclude(self, mock_extract, mock_render, mock_llm):
        """When card_selection.suspended is missing, should default to 'exclude'."""
        mock_extract.return_value = ([{"card_id": 1, "word": "test"}], [])
        mock_render.return_value = "prompt"
        mock_llm.return_value = _ok_llm_result()

        # Config with card_selection but no suspended
        config = _with_languages({
            "llm": {"api_key": "sk-test"},
            "card_selection": {"limit": 10, "strategy": "most_fails"},
        })
        col = MagicMock()

        generate_story(col, config, deck_id=42)

        mock_extract.assert_called_once()
        assert mock_extract.call_args[1]["suspended"] == "exclude"

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_missing_limit_defaults_to_ten(self, mock_extract, mock_render, mock_llm):
        """When card_selection.limit is missing, should default to 10."""
        mock_extract.return_value = ([{"card_id": 1, "word": "test"}], [])
        mock_render.return_value = "prompt"
        mock_llm.return_value = _ok_llm_result()

        # Config with card_selection but no limit
        config = _with_languages({
            "llm": {"api_key": "sk-test"},
            "card_selection": {"strategy": "most_fails"},
        })
        col = MagicMock()

        generate_story(col, config, deck_id=42)

        mock_extract.assert_called_once()
        assert mock_extract.call_args[1]["limit"] == 10
