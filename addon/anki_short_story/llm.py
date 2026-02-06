"""LLM API integration — supports multiple providers.

Uses urllib (stdlib) for HTTP calls. No external dependencies beyond stdlib.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request


def call_llm(
    prompt: str | list[dict[str, str]],
    config: dict,
) -> str | None:
    """Call LLM API based on provider in config.

    Args:
        prompt: Either a string (converted to single user message) or a messages list
        config: LLM config dict with keys: provider, api_key, model, max_tokens

    Returns:
        Assistant's message content, or None on error.
    """
    provider = config.get("provider", "openai")

    if provider == "openai":
        return _call_openai(prompt, config)
    elif provider == "anthropic":
        return _call_anthropic(prompt, config)
    else:
        return None


def _call_openai(prompt: str | list[dict[str, str]], config: dict) -> str | None:
    """Call OpenAI Chat Completions API.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        Assistant's message content, or None on any error (network, API, invalid response).
    """
    api_key = config.get("api_key", "")
    model = config.get("model", "gpt-4o-mini")
    max_tokens = config.get("max_tokens", 1000)

    # Convert string prompt to messages format (enables multi-turn conversations)
    messages = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]

    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
    }

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
    except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError):
        return None


def _call_anthropic(prompt: str | list[dict[str, str]], config: dict) -> str | None:
    """Call Anthropic Messages API.

        Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        Assistant's message content, or None on error.
    """
    api_key = config.get("api_key", "")
    model = config.get("model", "claude-3-5-sonnet-20241022")
    max_tokens = config.get("max_tokens", 1000)

    # Convert string prompt to messages format
    if isinstance(prompt, str):
        messages = [{"role": "user", "content": prompt}]
    else:
        messages = prompt

    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
    }

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            # Anthropic returns {content: [{type: "text", text: "..."}]}
            return data["content"][0]["text"]
    except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError):
        return None
