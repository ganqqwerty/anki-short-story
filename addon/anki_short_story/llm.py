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
_TIMEOUT_MSG = "Request timed out. Try again."


def _err(caller: str, error: ErrorInfo) -> tuple[None, ErrorInfo, bool]:
    """Log a provider error and return the (None, error, truncated) tuple."""
    logger.warning("%s: %s", caller, error.debug_message)
    return None, error, False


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



def call_llm_v2(
    prompt: str | list[dict[str, str]],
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

    truncated = False
    if provider == "local":
        base_url = config.get("base_url", "http://127.0.0.1:8765/v1")
        content, error, truncated = _call_openai(prompt, config, base_url=base_url)
    elif provider in _PROVIDER_DISPATCH:
        # Look up via globals() so unittest.mock.patch still works
        fn = globals()[_PROVIDER_DISPATCH[provider]]
        content, error, truncated = fn(prompt, config)
    else:
        from .errors import config_error
        content, error = None, config_error(f"Unsupported LLM provider: {provider}")

    if content:
        logger.debug("call_llm_v2: response length=%d, truncated=%s", len(content), truncated)
    return LLMResult(content=content, error=error, truncated=truncated)


def _call_openai(
    prompt: str | list[dict[str, str]],
    config: dict,
    base_url: str = "https://api.openai.com/v1"
) -> tuple[str | None, ErrorInfo | None, bool]:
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
    max_tokens = config.get("max_tokens", 4096)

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

    structured = config.get("structured_output")
    if structured and "schema" in structured:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "annotated_story",
                "strict": True,
                "schema": structured["schema"],
            },
        }

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            choice = data["choices"][0]
            content = str(choice["message"]["content"])
            truncated = choice.get("finish_reason") == "length"
            logger.debug("_call_openai: response length=%d, truncated=%s", len(content), truncated)
            return content, None, truncated
    except urllib.error.HTTPError as e:
        return _err("_call_openai", _categorize_http_error("openai", e))
    except urllib.error.URLError as e:
        return _err("_call_openai", network_error("openai", e))
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        return _err("_call_openai", parse_error("openai", e))
    except TimeoutError as e:
        return _err("_call_openai", network_error("openai", e, _TIMEOUT_MSG))


def _call_gemini(prompt: str | list[dict[str, str]], config: dict) -> tuple[str | None, ErrorInfo | None, bool]:
    """Call Google Gemini generateContent API.

    Args:
        prompt: Either a string or a messages list (OpenAI format, auto-converted)
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    api_key = config.get("api_key", "")
    model = config.get("model", "gemini-2.0-flash")
    max_tokens = config.get("max_tokens", 4096)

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

    structured = config.get("structured_output")
    if structured and "schema" in structured:
        body["generationConfig"]["responseMimeType"] = "application/json"
        body["generationConfig"]["responseSchema"] = structured["schema"]

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            candidate = data["candidates"][0]
            content = str(candidate["content"]["parts"][0]["text"])
            truncated = candidate.get("finishReason") == "MAX_TOKENS"
            logger.debug("_call_gemini: response length=%d, truncated=%s", len(content), truncated)
            return content, None, truncated
    except urllib.error.HTTPError as e:
        return _err("_call_gemini", _categorize_http_error("gemini", e))
    except urllib.error.URLError as e:
        return _err("_call_gemini", network_error("gemini", e))
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        return _err("_call_gemini", parse_error("gemini", e))
    except TimeoutError as e:
        return _err("_call_gemini", network_error("gemini", e, _TIMEOUT_MSG))


def _call_anthropic(prompt: str | list[dict[str, str]], config: dict) -> tuple[str | None, ErrorInfo | None, bool]:
    """Call Anthropic Messages API.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    api_key = config.get("api_key", "")
    model = config.get("model", "claude-sonnet-4-5-20250929")
    max_tokens = config.get("max_tokens", 4096)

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
            truncated = data.get("stop_reason") == "max_tokens"
            logger.debug("_call_anthropic: response length=%d, truncated=%s", len(content), truncated)
            return content, None, truncated
    except urllib.error.HTTPError as e:
        return _err("_call_anthropic", _categorize_http_error("anthropic", e))
    except urllib.error.URLError as e:
        return _err("_call_anthropic", network_error("anthropic", e))
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        return _err("_call_anthropic", parse_error("anthropic", e))
    except TimeoutError as e:
        return _err("_call_anthropic", network_error("anthropic", e, _TIMEOUT_MSG))


def _call_grok(prompt: str | list[dict[str, str]], config: dict) -> tuple[str | None, ErrorInfo | None, bool]:
    """Call Grok API (xAI) — OpenAI-compatible endpoint.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    return _call_openai(prompt, config, base_url="https://api.x.ai/v1")


def _call_deepseek(prompt: str | list[dict[str, str]], config: dict) -> tuple[str | None, ErrorInfo | None, bool]:
    """Call DeepSeek API — OpenAI-compatible endpoint.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    return _call_openai(prompt, config, base_url="https://api.deepseek.com/v1")


def _call_qwen(prompt: str | list[dict[str, str]], config: dict) -> tuple[str | None, ErrorInfo | None, bool]:
    """Call Qwen API (Alibaba Cloud DashScope) — OpenAI-compatible endpoint.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    return _call_openai(prompt, config, base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1")


def _get_gigachat_token(api_key: str) -> tuple[str | None, ErrorInfo | None]:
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
        err = _categorize_http_error("gigachat", e)
        logger.warning("_get_gigachat_token: %s", err.debug_message)
        return None, err
    except urllib.error.URLError as e:
        err = network_error("gigachat", e)
        logger.warning("_get_gigachat_token: %s", err.debug_message)
        return None, err
    except (KeyError, json.JSONDecodeError) as e:
        err = parse_error("gigachat", e)
        logger.warning("_get_gigachat_token: %s", err.debug_message)
        return None, err


def _call_gigachat(prompt: str | list[dict[str, str]], config: dict) -> tuple[str | None, ErrorInfo | None, bool]:
    """Call GigaChat Chat Completions API with OAuth authentication.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    api_key = config.get("api_key", "")
    model = config.get("model", "GigaChat")
    max_tokens = config.get("max_tokens", 4096)

    # Get OAuth token (fetches a new token for each request)
    token, token_error = _get_gigachat_token(api_key)
    if token_error:
        return None, token_error, False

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
            choice = data["choices"][0]
            content = str(choice["message"]["content"])
            truncated = choice.get("finish_reason") == "length"
            logger.debug("_call_gigachat: response length=%d, truncated=%s", len(content), truncated)
            return content, None, truncated
    except urllib.error.HTTPError as e:
        return _err("_call_gigachat", _categorize_http_error("gigachat", e))
    except urllib.error.URLError as e:
        return _err("_call_gigachat", network_error("gigachat", e))
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        return _err("_call_gigachat", parse_error("gigachat", e))
    except TimeoutError as e:
        return _err("_call_gigachat", network_error("gigachat", e, _TIMEOUT_MSG))


# Provider → function name mapping. Looked up via globals() at runtime so
# unittest.mock.patch on individual _call_* functions still works.
_PROVIDER_DISPATCH: dict[str, str] = {
    "openai": "_call_openai",
    "gemini": "_call_gemini",
    "anthropic": "_call_anthropic",
    "grok": "_call_grok",
    "deepseek": "_call_deepseek",
    "qwen": "_call_qwen",
    "gigachat": "_call_gigachat",
}
