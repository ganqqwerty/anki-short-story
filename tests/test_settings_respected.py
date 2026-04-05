"""Test that settings are actually respected (not ignored) during story generation.

This test verifies that when users configure settings via the Settings dialog,
those settings are actually used — not silently ignored or overridden by
hardcoded values.
"""

from unittest.mock import MagicMock, patch

from anki_short_story.errors import LLMResult
from anki_short_story.story_service import generate_story, refine_story

# ---------------------------------------------------------------------------
# LLM Settings Respected
# ---------------------------------------------------------------------------


class TestLLMSettingsRespected:
    """Test that LLM configuration from settings is used during generation."""

    _CARD_DATA = [
        {"card_id": 1, "word": "apple", "definition": "a fruit", "sentence": "eat an apple", "again_count": "3"}
    ]

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_generate_story_uses_llm_config(self, mock_render, mock_llm):
        """Config dict should be passed to call_llm (not hardcoded values)."""
        captured = {}
        mock_render.return_value = "rendered prompt"

        def _capture(_prompt, llm_config):
            captured["llm_config"] = llm_config
            return LLMResult(content="story text")

        mock_llm.side_effect = _capture

        config = {
            "llm": {
                "api_key": "sk-custom-key",
                "provider": "openai",
                "model": "gpt-4o",
                "max_tokens": 2000,
            }
        }
        col = MagicMock()

        generate_story(col, config, card_data=self._CARD_DATA)

        assert captured["llm_config"] == config["llm"]

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_generate_story_uses_prompt_template(self, mock_render, mock_llm):
        """Custom prompt template from config should be rendered."""
        captured = {}

        def _capture(card_data, template, *, extra_context=None):
            captured["card_data"] = card_data
            captured["template"] = template
            captured["extra_context"] = extra_context
            return "rendered"

        mock_render.side_effect = _capture
        mock_render.return_value = "rendered"
        mock_llm.return_value = LLMResult(content="story")

        custom_template = "Custom template: {% for card in cards %}{{ card.word }}{% endfor %}"
        config = {
            "llm": {"api_key": "sk-test", "prompt_template": custom_template}
        }
        col = MagicMock()

        generate_story(col, config, card_data=self._CARD_DATA)

        assert captured["template"] == custom_template
        assert captured["card_data"] == self._CARD_DATA
        assert captured["extra_context"] == {}

    @patch("anki_short_story.llm.call_llm_v2")
    def test_refine_story_uses_llm_config(self, mock_llm):
        """Tweaks should use config for LLM calls."""
        captured = {}

        def _capture(_messages, llm_config):
            captured["llm_config"] = llm_config
            return LLMResult(content="refined story")

        mock_llm.side_effect = _capture

        config = {
            "llm": {
                "api_key": "sk-custom",
                "provider": "anthropic",
                "model": "claude-3-sonnet",
                "max_tokens": 1500,
            }
        }
        conversation = [
            {"role": "user", "content": "original prompt"},
            {"role": "assistant", "content": "original story"},
        ]

        refine_story(config, conversation, "Make it shorter")

        assert captured["llm_config"] == config["llm"]


# ---------------------------------------------------------------------------
# Card Selection Settings Respected
# ---------------------------------------------------------------------------


class TestCardSelectionSettingsRespected:
    """Test that card selection settings affect data extraction."""

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_card_limit_is_respected(self, mock_extract, mock_render, mock_llm):
        """card_selection.limit should be passed to extraction."""
        mock_extract.return_value = ([{"card_id": 1, "word": "test"}], [])
        mock_render.return_value = "prompt"
        mock_llm.return_value = LLMResult(content="story")

        config = {
            "llm": {"api_key": "sk-test"},
            "card_selection": {"limit": 25},
        }
        col = MagicMock()

        generate_story(col, config, deck_id=42)

        mock_extract.assert_called_once()
        assert mock_extract.call_args[1]["limit"] == 25

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_days_back_is_respected(self, mock_extract, mock_render, mock_llm):
        """card_selection.days_back should be passed to extraction."""
        mock_extract.return_value = ([{"card_id": 1, "word": "test"}], [])
        mock_render.return_value = "prompt"
        mock_llm.return_value = LLMResult(content="story")

        config = {
            "llm": {"api_key": "sk-test"},
            "card_selection": {"days_back": 7},
        }
        col = MagicMock()

        generate_story(col, config, deck_id=42)

        mock_extract.assert_called_once()
        assert mock_extract.call_args[1]["days_back"] == 7

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_strategy_is_respected(self, mock_extract, mock_render, mock_llm):
        """card_selection.strategy should be passed to extraction."""
        mock_extract.return_value = ([{"card_id": 1, "word": "test"}], [])
        mock_render.return_value = "prompt"
        mock_llm.return_value = LLMResult(content="story")

        config = {
            "llm": {"api_key": "sk-test"},
            "card_selection": {"strategy": "most_fails_hards"},
        }
        col = MagicMock()

        generate_story(col, config, deck_id=42)

        mock_extract.assert_called_once()
        assert mock_extract.call_args[1]["strategy"] == "most_fails_hards"

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_suspended_is_respected(self, mock_extract, mock_render, mock_llm):
        """card_selection.suspended should be passed to extraction."""
        mock_extract.return_value = ([{"card_id": 1, "word": "test"}], [])
        mock_render.return_value = "prompt"
        mock_llm.return_value = LLMResult(content="story")

        config = {
            "llm": {"api_key": "sk-test"},
            "card_selection": {"suspended": "include"},
        }
        col = MagicMock()

        generate_story(col, config, deck_id=42)

        mock_extract.assert_called_once()
        assert mock_extract.call_args[1]["suspended"] == "include"

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_randomize_order_is_respected(self, mock_render, mock_llm):
        """randomize_order=true should shuffle cards."""
        mock_render.return_value = "prompt"
        mock_llm.return_value = LLMResult(content="story")

        card_data = [{"card_id": i, "word": f"w{i}", "definition": "", "sentence": "", "again_count": "1"}
                     for i in range(20)]

        config = {
            "llm": {"api_key": "sk-test"},
            "card_selection": {"randomize_order": True},
        }
        col = MagicMock()

        # Run multiple times — should get different orders
        orders = set()
        for _ in range(5):
            generate_story(col, config, card_data=list(card_data))
            rendered_cards = mock_render.call_args[0][0]
            orders.add(tuple(c["card_id"] for c in rendered_cards))

        assert len(orders) > 1, "Expected different card orders when randomize_order=True"


# ---------------------------------------------------------------------------
# LLM Provider Routing
# ---------------------------------------------------------------------------


class TestLLMProviderSettingRespected:
    """Test that llm.provider routes to the correct API."""

    @patch("anki_short_story.llm._call_openai")
    def test_provider_openai_calls_openai(self, mock_openai):
        """When provider='openai', should call OpenAI API."""
        from anki_short_story.llm import call_llm_v2

        mock_openai.return_value = ("story from openai", None, False)

        config = {"provider": "openai", "api_key": "sk-test", "model": "gpt-4o", "max_tokens": 1000}
        messages = [{"role": "user", "content": "test"}]

        result = call_llm_v2(messages, config)

        assert result.content == "story from openai"
        mock_openai.assert_called_once()

    @patch("anki_short_story.llm._call_gemini")
    def test_provider_gemini_calls_gemini(self, mock_gemini):
        """When provider='gemini', should call Gemini API."""
        from anki_short_story.llm import call_llm_v2

        mock_gemini.return_value = ("story from gemini", None, False)

        config = {"provider": "gemini", "api_key": "test-key", "model": "gemini-pro", "max_tokens": 1000}
        messages = [{"role": "user", "content": "test"}]

        result = call_llm_v2(messages, config)

        assert result.content == "story from gemini"
        mock_gemini.assert_called_once()

    @patch("anki_short_story.llm._call_anthropic")
    def test_provider_anthropic_calls_anthropic(self, mock_anthropic):
        """When provider='anthropic', should call Anthropic API."""
        from anki_short_story.llm import call_llm_v2

        mock_anthropic.return_value = ("story from claude", None, False)

        config = {
            "provider": "anthropic",
            "api_key": "test-key",
            "model": "claude-3-sonnet",
            "max_tokens": 1000,
        }
        messages = [{"role": "user", "content": "test"}]

        result = call_llm_v2(messages, config)

        assert result.content == "story from claude"
        mock_anthropic.assert_called_once()


# ---------------------------------------------------------------------------
# Max Tokens Respected for Each Provider
# ---------------------------------------------------------------------------


class TestMaxTokensRespected:
    """Test that max_tokens from config is passed to each LLM provider."""

    @patch("anki_short_story.llm._call_openai")
    def test_openai_receives_max_tokens(self, mock_openai):
        """OpenAI should receive max_tokens from config."""
        from anki_short_story.llm import call_llm_v2

        captured = {}

        def _capture(_messages, config):
            captured["config"] = config
            return ("story", None, False)

        mock_openai.side_effect = _capture

        config = {"provider": "openai", "api_key": "sk-test", "model": "gpt-4o", "max_tokens": 3000}
        messages = [{"role": "user", "content": "test"}]

        call_llm_v2(messages, config)

        assert captured["config"]["max_tokens"] == 3000

    @patch("anki_short_story.llm._call_gemini")
    def test_gemini_receives_max_tokens(self, mock_gemini):
        """Gemini should receive max_tokens from config."""
        from anki_short_story.llm import call_llm_v2

        captured = {}

        def _capture(_messages, config):
            captured["config"] = config
            return ("story", None, False)

        mock_gemini.side_effect = _capture

        config = {"provider": "gemini", "api_key": "test-key", "model": "gemini-pro", "max_tokens": 2500}
        messages = [{"role": "user", "content": "test"}]

        call_llm_v2(messages, config)

        assert captured["config"]["max_tokens"] == 2500

    @patch("anki_short_story.llm._call_anthropic")
    def test_anthropic_receives_max_tokens(self, mock_anthropic):
        """Anthropic should receive max_tokens from config."""
        from anki_short_story.llm import call_llm_v2

        captured = {}

        def _capture(_messages, config):
            captured["config"] = config
            return ("story", None, False)

        mock_anthropic.side_effect = _capture

        config = {
            "provider": "anthropic",
            "api_key": "test-key",
            "model": "claude-3-sonnet",
            "max_tokens": 4000,
        }
        messages = [{"role": "user", "content": "test"}]

        call_llm_v2(messages, config)

        assert captured["config"]["max_tokens"] == 4000
