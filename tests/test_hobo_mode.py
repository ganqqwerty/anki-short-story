"""Tests for Hobo Mode detection and URL generation."""

from anki_short_story.hobo_mode import (
    ProviderURL,
    encode_prompt_for_url,
    generate_provider_urls,
    is_hobo_mode_active,
    is_prompt_too_long,
)


def test_is_hobo_mode_active_no_api_key():
    """Hobo Mode activates when API key is missing."""
    config = {"llm": {"api_key": ""}}
    state = is_hobo_mode_active(config)
    assert state.active is True
    assert state.reason == "no_api_key"


def test_is_hobo_mode_active_whitespace_key():
    """Hobo Mode activates when API key is whitespace."""
    config = {"llm": {"api_key": "   "}}
    state = is_hobo_mode_active(config)
    assert state.active is True
    assert state.reason == "no_api_key"


def test_is_hobo_mode_active_forced():
    """Hobo Mode activates when forced by setting."""
    config = {"llm": {"api_key": "sk-valid"}, "always_show_hobo_mode": True}
    state = is_hobo_mode_active(config)
    assert state.active is True
    assert state.reason == "forced_by_setting"


def test_is_hobo_mode_inactive_with_key():
    """Normal mode when API key present and not forced."""
    config = {"llm": {"api_key": "sk-valid"}, "always_show_hobo_mode": False}
    state = is_hobo_mode_active(config)
    assert state.active is False
    assert state.reason == ""


def test_is_hobo_mode_handles_malformed_config():
    """Gracefully handle missing or malformed config."""
    assert is_hobo_mode_active({}).active is True  # No llm section
    assert is_hobo_mode_active({"llm": None}).active is True  # Null llm


def test_encode_prompt_for_url():
    """URL encoding handles special characters."""
    prompt = "Tell a story about cats & dogs!"
    encoded = encode_prompt_for_url(prompt)
    assert " " not in encoded
    assert "&" not in encoded
    # Should be percent-encoded or plus-encoded
    assert "+" in encoded or "%20" in encoded


def test_is_prompt_too_long():
    """Detects prompts exceeding URL length limits."""
    short = "Short prompt"
    long = "x" * 12000

    too_long, length = is_prompt_too_long(short, max_length=10000)
    assert too_long is False
    assert length < 10000

    too_long, length = is_prompt_too_long(long, max_length=10000)
    assert too_long is True
    assert length > 10000


def test_generate_provider_urls_structure():
    """Provider URLs have correct structure."""
    prompt = "Short prompt"
    providers = generate_provider_urls(prompt)

    assert len(providers) == 4
    assert all(isinstance(p, ProviderURL) for p in providers)
    assert all(p.url for p in providers)
    assert all(p.name for p in providers)

    # Check all expected providers are present
    names = [p.name for p in providers]
    assert "ChatGPT" in names
    assert "Claude" in names
    assert "Grok" in names
    assert "Google AI" in names


def test_generate_provider_urls_with_prefill():
    """All providers now support prefilling."""
    prompt = "Test prompt"
    providers = generate_provider_urls(prompt)

    # All providers should support prefill and have prefilled URLs
    for p in providers:
        assert p.supports_prefill is True
        assert p.prefilled_url is not None
        assert prompt.replace(" ", "+") in p.prefilled_url or "Test+prompt" in p.prefilled_url
