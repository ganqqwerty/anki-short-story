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
    elif provider == "gemini":
        return _call_gemini(prompt, config)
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
            return str(data["choices"][0]["message"]["content"])
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError):
        return None


def _call_gemini(prompt: str | list[dict[str, str]], config: dict) -> str | None:
    """Call Google Gemini generateContent API.

    Args:
        prompt: Either a string or a messages list (OpenAI format, auto-converted)
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        Generated text, or None on any error.
    """
    api_key = config.get("api_key", "")
    model = config.get("model", "gemini-2.0-flash")
    max_tokens = config.get("max_tokens", 1000)

    # Convert to Gemini contents format
    if isinstance(prompt, list):
        contents = []
        for msg in prompt:
            role = "model" if msg["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})
    else:
        contents = [{"role": "user", "parts": [{"text": prompt}]}]

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
        f":generateContent?key={api_key}"
    )
    headers = {"Content-Type": "application/json"}
    body = {
        "contents": contents,
        "generationConfig": {"maxOutputTokens": max_tokens},
    }

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return str(data["candidates"][0]["content"]["parts"][0]["text"])
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError):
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
    model = config.get("model", "claude-sonnet-4-5-20250929")
    max_tokens = config.get("max_tokens", 1000)

    messages = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]

    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    body = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": messages,
    }

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return str(data["content"][0]["text"])
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError):
        return None
