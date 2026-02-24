"""LLM API integration — supports multiple providers.

Uses urllib (stdlib) for HTTP calls. No external dependencies beyond stdlib.
"""

from __future__ import annotations

import base64
import json
import logging
import urllib.error
import urllib.request
import uuid
from typing import Union

from .errors import (
    ErrorCategory,
    ErrorInfo,
    LLMResult,
    auth_error,
    network_error,
    parse_error,
    provider_error,
)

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


def _categorize_http_error(provider: str, e: urllib.error.HTTPError) -> ErrorInfo:
    """Categorize HTTP errors by status code.

    Args:
        provider: Provider name (e.g., "openai", "gemini")
        e: The HTTPError exception

    Returns:
        Structured ErrorInfo with appropriate category and messages.
    """
    body = ""
    try:
        body = e.read().decode("utf-8", errors="replace")
    except Exception:
        pass

    if e.code == 401:
        return auth_error(provider, e.code, body)
    elif e.code == 429:
        # Try to parse Retry-After header
        retry_after = None
        if "Retry-After" in e.headers:
            try:
                retry_after = int(e.headers["Retry-After"])
            except ValueError:
                pass
        from .errors import rate_limit_error
        return rate_limit_error(provider, e.code, retry_after)
    elif 400 <= e.code < 500:
        return provider_error(provider, f"HTTP {e.code}: {body[:100]}", e.code)
    elif 500 <= e.code < 600:
        return provider_error(provider, f"Server error (HTTP {e.code})", e.code)
    else:
        return ErrorInfo(
            category=ErrorCategory.UNKNOWN,
            user_message=f"Unexpected error from {provider}. Try again.",
            debug_message=f"{provider} HTTP {e.code}: {body[:200]}",
            retryable=True,
            http_status=e.code,
            provider=provider,
        )


def call_llm(
    prompt: Union[str, list[dict[str, str]]],
    config: dict,
) -> Union[str, None]:
    """Call LLM API based on provider in config.

    Args:
        prompt: Either a string (converted to single user message) or a messages list
        config: LLM config dict with keys: provider, api_key, model, max_tokens

    Returns:
        Assistant's message content, or None on error (backward compatible).

    Note:
        This function is backward compatible and returns str | None. For structured
        error information, use call_llm_v2() instead.
    """
    provider = config.get("provider", "openai")
    model = config.get("model", "")
    prompt_length = len(prompt) if isinstance(prompt, str) else sum(len(m.get("content", "")) for m in prompt)
    logger.info("Calling LLM: provider=%s, model=%s, prompt_length=%d", provider, model, prompt_length)

    if provider == "openai":
        content, error = _call_openai(prompt, config)
    elif provider == "gemini":
        content, error = _call_gemini(prompt, config)
    elif provider == "anthropic":
        content, error = _call_anthropic(prompt, config)
    elif provider == "grok":
        content, error = _call_grok(prompt, config)
    elif provider == "deepseek":
        content, error = _call_deepseek(prompt, config)
    elif provider == "qwen":
        content, error = _call_qwen(prompt, config)
    elif provider == "gigachat":
        content, error = _call_gigachat(prompt, config)
    else:
        content, error = None, None

    if error:
        logger.debug("call_llm: %s", error.debug_message)
    if content:
        logger.debug("call_llm: response length=%d", len(content))
    return content


def call_llm_v2(
    prompt: Union[str, list[dict[str, str]]],
    config: dict,
) -> LLMResult:
    """Call LLM API with structured error handling.

    Args:
        prompt: Either a string (converted to single user message) or a messages list
        config: LLM config dict with keys: provider, api_key, model, max_tokens

    Returns:
        LLMResult with content (on success) or error (on failure).
    """
    provider = config.get("provider", "openai")
    model = config.get("model", "")
    prompt_length = len(prompt) if isinstance(prompt, str) else sum(len(m.get("content", "")) for m in prompt)
    logger.info("Calling LLM: provider=%s, model=%s, prompt_length=%d", provider, model, prompt_length)
    logger.debug("call_llm_v2: prompt=%s", prompt)

    if provider == "openai":
        content, error = _call_openai(prompt, config)
    elif provider == "gemini":
        content, error = _call_gemini(prompt, config)
    elif provider == "anthropic":
        content, error = _call_anthropic(prompt, config)
    elif provider == "grok":
        content, error = _call_grok(prompt, config)
    elif provider == "deepseek":
        content, error = _call_deepseek(prompt, config)
    elif provider == "qwen":
        content, error = _call_qwen(prompt, config)
    elif provider == "gigachat":
        content, error = _call_gigachat(prompt, config)
    else:
        from .errors import config_error
        content, error = None, config_error(f"Unsupported LLM provider: {provider}")

    if content:
        logger.debug("call_llm_v2: response length=%d", len(content))
    return LLMResult(content=content, error=error)


def _call_openai(
    prompt: Union[str, list[dict[str, str]]],
    config: dict,
    base_url: str = "https://api.openai.com/v1"
) -> tuple[Union[str, None], Union[ErrorInfo, None]]:
    """Call OpenAI Chat Completions API (or compatible endpoints).

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens
        base_url: Base URL for the API (default: OpenAI, override for compatible providers)

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    api_key = config.get("api_key", "")
    model = config.get("model", "gpt-4o-mini")
    max_tokens = config.get("max_tokens", 1000)

    # Convert string prompt to messages format (enables multi-turn conversations)
    messages = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]

    url = f"{base_url}/chat/completions"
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
            return content, None
    except urllib.error.HTTPError as e:
        error = _categorize_http_error("openai", e)
        logger.warning("_call_openai: %s", error.debug_message)
        return None, error
    except urllib.error.URLError as e:
        error = network_error("openai", e)
        logger.warning("_call_openai: %s", error.debug_message)
        return None, error
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        # Try to get response for context (may not be available)
        error = parse_error("openai", e)
        logger.warning("_call_openai: %s", error.debug_message)
        return None, error
    except TimeoutError as e:
        error = network_error("openai", e, "Request timed out. Try again.")
        logger.warning("_call_openai: %s", error.debug_message)
        return None, error


def _call_gemini(prompt: Union[str, list[dict[str, str]]], config: dict) -> tuple[Union[str, None], Union[ErrorInfo, None]]:
    """Call Google Gemini generateContent API.

    Args:
        prompt: Either a string or a messages list (OpenAI format, auto-converted)
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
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
            return content, None
    except urllib.error.HTTPError as e:
        error = _categorize_http_error("gemini", e)
        logger.warning("_call_gemini: %s", error.debug_message)
        return None, error
    except urllib.error.URLError as e:
        error = network_error("gemini", e)
        logger.warning("_call_gemini: %s", error.debug_message)
        return None, error
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        error = parse_error("gemini", e)
        logger.warning("_call_gemini: %s", error.debug_message)
        return None, error
    except TimeoutError as e:
        error = network_error("gemini", e, "Request timed out. Try again.")
        logger.warning("_call_gemini: %s", error.debug_message)
        return None, error


def _call_anthropic(prompt: Union[str, list[dict[str, str]]], config: dict) -> tuple[Union[str, None], Union[ErrorInfo, None]]:
    """Call Anthropic Messages API.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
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
            return content, None
    except urllib.error.HTTPError as e:
        error = _categorize_http_error("anthropic", e)
        logger.warning("_call_anthropic: %s", error.debug_message)
        return None, error
    except urllib.error.URLError as e:
        error = network_error("anthropic", e)
        logger.warning("_call_anthropic: %s", error.debug_message)
        return None, error
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        error = parse_error("anthropic", e)
        logger.warning("_call_anthropic: %s", error.debug_message)
        return None, error
    except TimeoutError as e:
        error = network_error("anthropic", e, "Request timed out. Try again.")
        logger.warning("_call_anthropic: %s", error.debug_message)
        return None, error


def _call_grok(prompt: Union[str, list[dict[str, str]]], config: dict) -> tuple[Union[str, None], Union[ErrorInfo, None]]:
    """Call Grok API (xAI) — OpenAI-compatible endpoint.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    return _call_openai(prompt, config, base_url="https://api.x.ai/v1")


def _call_deepseek(prompt: Union[str, list[dict[str, str]]], config: dict) -> tuple[Union[str, None], Union[ErrorInfo, None]]:
    """Call DeepSeek API — OpenAI-compatible endpoint.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    return _call_openai(prompt, config, base_url="https://api.deepseek.com/v1")


def _call_qwen(prompt: Union[str, list[dict[str, str]]], config: dict) -> tuple[Union[str, None], Union[ErrorInfo, None]]:
    """Call Qwen API (Alibaba Cloud DashScope) — OpenAI-compatible endpoint.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    return _call_openai(prompt, config, base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1")


def _get_gigachat_token(api_key: str) -> tuple[Union[str, None], Union[ErrorInfo, None]]:
    """Exchange client credentials for GigaChat OAuth access token.

    Args:
        api_key: Client Secret from GigaChat console

    Returns:
        (token, error): token on success, error on failure (one is always None).
    """
    url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
        "RqUID": str(uuid.uuid4()),  # Unique request ID
    }
    # Use client credentials grant with scope
    auth_str = base64.b64encode(f"{api_key}:".encode()).decode()
    headers["Authorization"] = f"Basic {auth_str}"

    body = "scope=GIGACHAT_API_PERS"  # Personal API scope

    try:
        req = urllib.request.Request(url, data=body.encode(), headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            token = data.get("access_token")
            if token:
                return str(token), None
            else:
                from .errors import config_error
                error = config_error(
                    "GigaChat token response missing access_token",
                    f"OAuth response: {data}"
                )
                logger.warning("_get_gigachat_token: %s", error.debug_message)
                return None, error
    except urllib.error.HTTPError as e:
        error = _categorize_http_error("gigachat", e)
        logger.warning("_get_gigachat_token: %s", error.debug_message)
        return None, error
    except urllib.error.URLError as e:
        error = network_error("gigachat", e)
        logger.warning("_get_gigachat_token: %s", error.debug_message)
        return None, error
    except (KeyError, json.JSONDecodeError) as e:
        error = parse_error("gigachat", e)
        logger.warning("_get_gigachat_token: %s", error.debug_message)
        return None, error


def _call_gigachat(prompt: Union[str, list[dict[str, str]]], config: dict) -> tuple[Union[str, None], Union[ErrorInfo, None]]:
    """Call GigaChat Chat Completions API with OAuth authentication.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    api_key = config.get("api_key", "")
    model = config.get("model", "GigaChat")
    max_tokens = config.get("max_tokens", 1000)

    # Get OAuth token (fetches a new token for each request)
    token, error = _get_gigachat_token(api_key)
    if error:
        return None, error

    messages = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]

    url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
    logger.debug("_call_gigachat: model=%s, url=%s", model, url)
    headers = {
        "Authorization": f"Bearer {token}",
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
            logger.debug("_call_gigachat: response length=%d", len(content))
            return content, None
    except urllib.error.HTTPError as e:
        error = _categorize_http_error("gigachat", e)
        logger.warning("_call_gigachat: %s", error.debug_message)
        return None, error
    except urllib.error.URLError as e:
        error = network_error("gigachat", e)
        logger.warning("_call_gigachat: %s", error.debug_message)
        return None, error
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        error = parse_error("gigachat", e)
        logger.warning("_call_gigachat: %s", error.debug_message)
        return None, error
    except TimeoutError as e:
        error = network_error("gigachat", e, "Request timed out. Try again.")
        logger.warning("_call_gigachat: %s", error.debug_message)
        return None, error
