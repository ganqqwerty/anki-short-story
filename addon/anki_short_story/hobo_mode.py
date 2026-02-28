"""Hobo Mode: Fallback UI for using external LLM providers without API keys.

This module provides pure functions for detecting Hobo Mode state and generating
provider URLs for manual prompt pasting. No Anki dependencies.
"""

from __future__ import annotations

from typing import NamedTuple
from urllib.parse import quote_plus


class HoboModeState(NamedTuple):
    """Detection result for Hobo Mode."""

    active: bool
    reason: str  # "no_api_key" or "forced_by_setting"


class ProviderURL(NamedTuple):
    """Provider information for template rendering."""

    name: str
    url: str
    supports_prefill: bool
    prefilled_url: str | None  # None if prompt too long or unsupported


def is_hobo_mode_active(config: dict) -> HoboModeState:
    """
    Determine if Hobo Mode should be active.

    Returns HoboModeState(active=True, reason="no_api_key") if no API key.
    Returns HoboModeState(active=True, reason="forced_by_setting") if forced.
    Returns HoboModeState(active=False, reason="") otherwise.
    """
    # Defensive: handle missing or malformed config
    llm_config = config.get("llm") if isinstance(config, dict) else {}
    api_key = llm_config.get("api_key", "") if isinstance(llm_config, dict) else ""

    # Empty string, None, or whitespace-only counts as "no key"
    if not api_key or not api_key.strip():
        return HoboModeState(active=True, reason="no_api_key")

    # Check forced setting
    always_hobo = config.get("always_show_hobo_mode", False)
    if always_hobo:
        return HoboModeState(active=True, reason="forced_by_setting")

    return HoboModeState(active=False, reason="")


def generate_provider_urls(prompt: str, max_url_length: int = 10000) -> list[ProviderURL]:
    """
    Generate provider URLs with optional prompt pre-filling.

    Providers that support URL-based prefilling will have the prompt
    automatically inserted into the URL. Others provide a clean base URL
    for manual pasting.
    """
    encoded_prompt = encode_prompt_for_url(prompt)

    # Provider configs: {name: {"base_url": str, "prefill_pattern": str | None}}
    providers_config = {
        "ChatGPT": {
            "base_url": "https://chat.openai.com/",
            "prefill_pattern": "https://chat.openai.com/?q={}"
        },
        "Claude": {
            "base_url": "https://claude.ai/new",
            "prefill_pattern": "https://claude.ai/new?q={}"
        },
        "Grok": {
            "base_url": "https://x.com/i/grok",
            "prefill_pattern": "https://x.com/i/grok?text={}"
        },
        "Google AI": {
            "base_url": "https://www.google.com/search?udm=50",
            "prefill_pattern": "https://www.google.com/search?udm=50&aep=11&q={}"
        },
    }

    result: list[ProviderURL] = []
    for name, config in providers_config.items():
        base_url = config["base_url"]
        prefill_pattern = config.get("prefill_pattern")

        supports_prefill = prefill_pattern is not None
        prefilled_url = None

        if supports_prefill and prefill_pattern:
            tentative_url = prefill_pattern.format(encoded_prompt)
            if len(tentative_url) <= max_url_length:
                prefilled_url = tentative_url

        result.append(
            ProviderURL(
                name=name,
                url=base_url,
                supports_prefill=supports_prefill,
                prefilled_url=prefilled_url,
            )
        )

    return result


def encode_prompt_for_url(prompt: str) -> str:
    """URL-encode prompt for query parameters."""
    return quote_plus(prompt)


def is_prompt_too_long(prompt: str, max_length: int = 10000) -> tuple[bool, int]:
    """
    Check if prompt would exceed URL length limits.

    Returns (is_too_long, encoded_length) tuple.
    """
    encoded = encode_prompt_for_url(prompt)
    return (len(encoded) > max_length, len(encoded))
