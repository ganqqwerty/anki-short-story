"""LLM API integration — supports multiple providers.

Uses urllib (stdlib) for HTTP calls. No external dependencies beyond stdlib.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

# HTTP header constants
_CONTENT_TYPE_JSON = "application/json"


def strip_llm_fences(text: str) -> str:
    """Remove markdown code fences from LLM response if present.

    LLMs often wrap responses in ```json ... ``` or similar fences.
    This strips them to get the raw content.
    """
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if lines[-1].strip() == "```":
            lines = lines[1:-1]
        else:
            lines = lines[1:]
        text = "\n".join(lines).strip()
    return text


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
    model = config.get("model", "")
    prompt_length = len(prompt) if isinstance(prompt, str) else sum(len(m.get("content", "")) for m in prompt)
    logger.info("Calling LLM: provider=%s, model=%s, prompt_length=%d", provider, model, prompt_length)

    if provider == "openai":
        result = _call_openai(prompt, config)
    elif provider == "gemini":
        result = _call_gemini(prompt, config)
    elif provider == "anthropic":
        result = _call_anthropic(prompt, config)
    else:
        result = None

    logger.debug("call_llm: response length=%s", len(result) if result else None)
    return result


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
    logger.debug("_call_openai: model=%s, url=%s", model, url)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": _CONTENT_TYPE_JSON,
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
            content = str(data["choices"][0]["message"]["content"])
            logger.debug("_call_openai: response length=%d", len(content))
            return content
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError) as e:
        logger.warning("_call_openai: error %s: %s", type(e).__name__, e)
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
    logger.debug("_call_gemini: model=%s", model)
    headers = {"Content-Type": _CONTENT_TYPE_JSON}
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
            content = str(data["candidates"][0]["content"]["parts"][0]["text"])
            logger.debug("_call_gemini: response length=%d", len(content))
            return content
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError) as e:
        logger.warning("_call_gemini: error %s: %s", type(e).__name__, e)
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
    logger.debug("_call_anthropic: model=%s, url=%s", model, url)
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": _CONTENT_TYPE_JSON,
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
            content = str(data["content"][0]["text"])
            logger.debug("_call_anthropic: response length=%d", len(content))
            return content
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError) as e:
        logger.warning("_call_anthropic: error %s: %s", type(e).__name__, e)
        return None
