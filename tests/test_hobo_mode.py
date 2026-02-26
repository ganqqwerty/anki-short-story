"""Tests for hobo_mode.py — fallback UI for external LLM providers.

Tests run outside Anki (no Anki dependencies in hobo_mode.py).
"""

from anki_short_story.hobo_mode import (
    encode_prompt_for_url,
    generate_provider_urls,
    is_hobo_mode_active,
    is_prompt_too_long,
)


# ---------------------------------------------------------------------------
# is_hobo_mode_active
# ---------------------------------------------------------------------------

class TestIsHoboModeActive:

    def test_no_api_key_returns_active(self):
        config = {"llm": {"api_key": ""}}
        state = is_hobo_mode_active(config)
        assert state.active is True
        assert state.reason == "no_api_key"

    def test_whitespace_only_key_returns_active(self):
        config = {"llm": {"api_key": "   "}}
        state = is_hobo_mode_active(config)
        assert state.active is True
        assert state.reason == "no_api_key"

    def test_with_api_key_returns_inactive(self):
        config = {"llm": {"api_key": "sk-realkey123"}}
        state = is_hobo_mode_active(config)
        assert state.active is False
        assert state.reason == ""

    def test_forced_by_setting_overrides_key(self):
        config = {"llm": {"api_key": "sk-realkey123"}, "always_show_hobo_mode": True}
        state = is_hobo_mode_active(config)
        assert state.active is True
        assert state.reason == "forced_by_setting"

    def test_empty_config_returns_active(self):
        state = is_hobo_mode_active({})
        assert state.active is True
        assert state.reason == "no_api_key"

    def test_missing_llm_key_returns_active(self):
        config = {"card_selection": {"limit": 10}}  # no llm section
        state = is_hobo_mode_active(config)
        assert state.active is True


# ---------------------------------------------------------------------------
# generate_provider_urls
# ---------------------------------------------------------------------------

class TestGenerateProviderUrls:

    def test_returns_all_providers(self):
        providers = generate_provider_urls("short prompt")
        names = {p.name for p in providers}
        assert "ChatGPT" in names
        assert "Claude" in names

    def test_prefills_for_short_prompt(self):
        providers = generate_provider_urls("hello world")
        # All providers with prefill support should have prefilled_url for short prompt
        for p in providers:
            if p.supports_prefill:
                assert p.prefilled_url is not None
                assert "hello" in p.prefilled_url.lower() or "%68%65" in p.prefilled_url.lower()

    def test_no_prefill_for_very_long_prompt(self):
        long_prompt = "x" * 20000
        providers = generate_provider_urls(long_prompt, max_url_length=100)
        for p in providers:
            assert p.prefilled_url is None

    def test_base_url_always_present(self):
        providers = generate_provider_urls("test")
        for p in providers:
            assert p.url.startswith("http")


# ---------------------------------------------------------------------------
# encode_prompt_for_url / is_prompt_too_long
# ---------------------------------------------------------------------------

class TestEncodePromptForUrl:

    def test_encodes_spaces(self):
        encoded = encode_prompt_for_url("hello world")
        assert "+" in encoded or "%20" in encoded

    def test_encodes_special_chars(self):
        encoded = encode_prompt_for_url("hello & world <test>")
        assert "&" not in encoded
        assert "<" not in encoded


class TestIsPromptTooLong:

    def test_short_prompt_not_too_long(self):
        too_long, length = is_prompt_too_long("hello", max_length=10000)
        assert too_long is False
        assert length > 0

    def test_long_prompt_is_too_long(self):
        long_prompt = "x" * 15000
        too_long, length = is_prompt_too_long(long_prompt, max_length=10000)
        assert too_long is True
        assert length > 10000

    def test_returns_encoded_length(self):
        prompt = "hello world"
        _, length = is_prompt_too_long(prompt)
        assert length == len(encode_prompt_for_url(prompt))
