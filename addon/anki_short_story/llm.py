"""LLM API integration — supports multiple providers.

Uses urllib (stdlib) for HTTP calls. No external dependencies beyond stdlib.
"""

from __future__ import annotations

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
from .model_defaults import DEFAULT_MODELS

logger = logging.getLogger(__name__)

# HTTP header constants
_CONTENT_TYPE_JSON = "application/json"
_GIGACHAT_AUTH_LOG = "_get_gigachat_token: %s"
_OPENAI_BASE_URL = "https://api.openai.com/v1"
_REQUEST_TIMEOUT_SECONDS = 180
_TOKEN_EXCHANGE_TIMEOUT_SECONDS = 30
_TIMEOUT_MSG = f"Request timed out after {_REQUEST_TIMEOUT_SECONDS} seconds. Try again."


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


def _truncate_for_log(value: object, limit: int = 300) -> str:
    """Return a string form for logging.

    ``limit`` is ignored intentionally so provider errors and malformed
    responses are logged in full.
    """
    del limit
    return value if isinstance(value, str) else repr(value)


def _serialize_for_log(value: object) -> str:
    """Serialize request/response payloads for full logging without truncation."""
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False)
    except TypeError:
        return repr(value)


def _openai_completion_limit_field(model: str, base_url: str) -> str:
    """Return the token-limit field expected by the target OpenAI endpoint/model."""
    normalized_base = base_url.rstrip("/")
    normalized_model = model.strip().lower()
    if normalized_base == _OPENAI_BASE_URL and normalized_model.startswith(("gpt-5", "gpt-6")):
        return "max_completion_tokens"
    return "max_tokens"


def _extract_openai_message_text(
    message: dict[str, object],
) -> tuple[str | None, ErrorInfo | None]:
    """Extract assistant text from an OpenAI chat-completions message.

    OpenAI-compatible APIs usually return ``message.content`` as a string, but
    some responses can use content-part arrays or include a top-level refusal.
    """
    refusal = message.get("refusal")
    if isinstance(refusal, str) and refusal.strip():
        logger.warning("OpenAI refusal received: %s", _truncate_for_log(refusal))
        return None, _openai_refusal_error(refusal)

    content = message.get("content")
    text = _extract_openai_content_text(content)
    if text is not None:
        return text, None

    preview = _truncate_for_log(message)
    logger.warning("OpenAI returned unsupported message.content shape: %s", preview)
    return None, parse_error(
        "openai",
        ValueError("Unsupported message.content shape"),
        response_preview=preview,
    )


def _openai_refusal_error(refusal: str) -> ErrorInfo:
    return ErrorInfo(
        category=ErrorCategory.PROVIDER,
        user_message=(
            "OpenAI refused the structured-output request. "
            "Try adjusting the prompt or model."
        ),
        debug_message=f"openai refusal: {refusal}",
        retryable=False,
        provider="openai",
    )


def _extract_openai_content_text(content: object) -> str | None:
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return _extract_openai_dict_text(content)
    if isinstance(content, list):
        return _extract_openai_list_text(content)
    return None


def _extract_openai_dict_text(content: dict[str, object]) -> str | None:
    text = content.get("text")
    if isinstance(text, str):
        return text
    if isinstance(text, dict):
        nested = text.get("value")
        if isinstance(nested, str):
            return nested
    return None


def _extract_openai_list_text(content: list[object]) -> str | None:
    text_parts = [
        text
        for part in content
        for text in [_extract_openai_part_text(part)]
        if text
    ]
    if text_parts:
        return "".join(text_parts)
    return None


def _extract_openai_part_text(part: object) -> str | None:
    if isinstance(part, str):
        return part
    if not isinstance(part, dict):
        return None

    text = _extract_openai_dict_text(part)
    if text is not None:
        return text
    if part.get("type") == "output_text":
        nested_output = part.get("content")
        if isinstance(nested_output, str):
            return nested_output
    return None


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
        full_body = _truncate_for_log(body)
        logger.warning("%s HTTP %s body: %s", provider, e.code, full_body)
        return provider_error(provider, f"HTTP {e.code}: {full_body}", e.code)
    elif 500 <= e.code < 600:
        return provider_error(provider, f"Server error (HTTP {e.code})", e.code)
    else:
        return ErrorInfo(
            category=ErrorCategory.UNKNOWN,
            user_message=f"Unexpected error from {provider}. Try again.",
            debug_message=f"{provider} HTTP {e.code}: {body}",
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
    max_tokens = config.get("max_tokens", 4096)
    prompt_length = len(prompt) if isinstance(prompt, str) else sum(len(m.get("content", "")) for m in prompt)
    logger.info(
        "Calling LLM: provider=%s, model=%s, prompt_length=%d, max_tokens=%s",
        provider,
        model,
        prompt_length,
        max_tokens,
    )
    logger.info("call_llm_v2: prompt=%s", _serialize_for_log(prompt))
    if config.get("structured_output"):
        schema = config["structured_output"].get("schema", {})
        logger.info(
            "call_llm_v2: structured_output enabled, provider=%s, schema_keys=%s, schema=%s",
            provider,
            sorted(schema.keys()) if isinstance(schema, dict) else type(schema).__name__,
            _serialize_for_log(schema),
        )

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


def _default_chat_options(provider: str, model: str, base_url: str) -> dict[str, object]:
    if model != DEFAULT_MODELS[provider]:
        return {}
    if provider == "openai" and base_url == _OPENAI_BASE_URL:
        return {"reasoning_effort": "none"}
    if provider == "deepseek":
        return {"thinking": {"type": "disabled"}}
    if provider == "qwen":
        return {"enable_thinking": False}
    return {}


def _call_openai(
    prompt: str | list[dict[str, str]],
    config: dict,
    base_url: str = _OPENAI_BASE_URL,
    *,
    provider: str = "openai",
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
    if config.get("provider") == "local":
        provider = "local"
    model = config.get("model") or DEFAULT_MODELS[provider]
    max_tokens = config.get("max_tokens", 4096)

    # Convert string prompt to messages format (enables multi-turn conversations)
    messages = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]

    url = f"{base_url}/chat/completions"
    logger.debug("_call_openai: model=%s, url=%s", model, url)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": _CONTENT_TYPE_JSON,
    }
    limit_field = _openai_completion_limit_field(model, base_url)
    body: dict = {
        "model": model,
        "messages": messages,
        limit_field: max_tokens,
        **_default_chat_options(provider, model, base_url),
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
        logger.debug(
            "_call_openai: structured response_format enabled, schema_name=%s",
            body["response_format"]["json_schema"]["name"],
        )
    logger.info(
        "_call_openai: request url=%s token_field=%s body=%s",
        url,
        limit_field,
        _serialize_for_log(body),
    )

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT_SECONDS) as resp:
            raw_body = resp.read().decode("utf-8")
            logger.info("_call_openai: raw_response=%s", raw_body)
            data = json.loads(raw_body)
            choice = data["choices"][0]
            message = choice["message"]
            finish_reason = choice.get("finish_reason")
            content, extraction_error = _extract_openai_message_text(message)
            logger.info(
                "_call_openai: finish_reason=%s, has_refusal=%s, content_type=%s",
                finish_reason,
                bool(message.get("refusal")),
                type(message.get("content")).__name__,
            )
            if extraction_error is not None:
                return _err("_call_openai", extraction_error)
            if content is None:
                return _err(
                    "_call_openai",
                    parse_error(
                        "openai",
                        ValueError("OpenAI response did not contain assistant text"),
                        response_preview=_truncate_for_log(raw_body),
                    ),
                )
            truncated = choice.get("finish_reason") == "length"
            logger.info("_call_openai: response length=%d, truncated=%s", len(content), truncated)
            return content, None, truncated
    except urllib.error.HTTPError as e:
        return _err("_call_openai", _categorize_http_error("openai", e))
    except urllib.error.URLError as e:
        return _err("_call_openai", network_error("openai", e))
    except (KeyError, IndexError, json.JSONDecodeError, ValueError) as e:
        return _err(
            "_call_openai",
            parse_error(
                "openai",
                e,
                response_preview=_truncate_for_log(locals().get("raw_body", "")),
            ),
        )
    except TimeoutError as e:
        return _err("_call_openai", network_error("openai", e, _TIMEOUT_MSG))


def _gemini_messages(prompt: str | list[dict[str, str]]) -> dict[str, object]:
    messages = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]
    contents = []
    system_parts = []
    for message in messages:
        part = {"text": message["content"]}
        if message["role"] == "system":
            system_parts.append(part)
        else:
            role = "model" if message["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [part]})
    body: dict[str, object] = {"contents": contents}
    if system_parts:
        body["systemInstruction"] = {"parts": system_parts}
    return body


def _call_gemini(prompt: str | list[dict[str, str]], config: dict) -> tuple[str | None, ErrorInfo | None, bool]:
    """Call Google Gemini generateContent API.

    Args:
        prompt: Either a string or a messages list (OpenAI format, auto-converted)
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    api_key = config.get("api_key", "")
    model = config.get("model") or DEFAULT_MODELS["gemini"]
    max_tokens = config.get("max_tokens", 4096)

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
        ":generateContent"
    )
    logger.debug("_call_gemini: model=%s", model)
    headers = {"Content-Type": _CONTENT_TYPE_JSON, "x-goog-api-key": api_key}
    generation_config: dict[str, object] = {"maxOutputTokens": max_tokens}
    body = _gemini_messages(prompt)
    body["generationConfig"] = generation_config

    structured = config.get("structured_output")
    if structured and "schema" in structured:
        generation_config["responseMimeType"] = _CONTENT_TYPE_JSON
        generation_config["responseJsonSchema"] = structured["schema"]

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT_SECONDS) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            candidate = data["candidates"][0]
            content = "".join(
                p["text"] for p in candidate["content"]["parts"]
                if not p.get("thought") and isinstance(p.get("text"), str)
            )
            if not content:
                raise ValueError("Gemini returned no visible text")
            truncated = candidate.get("finishReason") == "MAX_TOKENS"
            logger.debug("_call_gemini: response length=%d, truncated=%s", len(content), truncated)
            return content, None, truncated
    except urllib.error.HTTPError as e:
        return _err("_call_gemini", _categorize_http_error("gemini", e))
    except urllib.error.URLError as e:
        return _err("_call_gemini", network_error("gemini", e))
    except (KeyError, IndexError, ValueError) as e:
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
    model = config.get("model") or DEFAULT_MODELS["anthropic"]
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
        with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT_SECONDS) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = "".join(
                b["text"] for b in data["content"]
                if b.get("type") == "text" and isinstance(b.get("text"), str)
            )
            if not content:
                raise ValueError("Claude returned no visible text")
            truncated = data.get("stop_reason") == "max_tokens"
            logger.debug("_call_anthropic: response length=%d, truncated=%s", len(content), truncated)
            return content, None, truncated
    except urllib.error.HTTPError as e:
        return _err("_call_anthropic", _categorize_http_error("anthropic", e))
    except urllib.error.URLError as e:
        return _err("_call_anthropic", network_error("anthropic", e))
    except (KeyError, IndexError, ValueError) as e:
        return _err("_call_anthropic", parse_error("anthropic", e))
    except TimeoutError as e:
        return _err("_call_anthropic", network_error("anthropic", e, _TIMEOUT_MSG))


def _call_grok(prompt: str | list[dict[str, str]], config: dict) -> tuple[str | None, ErrorInfo | None, bool]:
    """Call the xAI Responses API without storing the conversation.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    model = config.get("model") or DEFAULT_MODELS["grok"]
    body = {
        "model": model,
        "input": prompt,
        "max_output_tokens": config.get("max_tokens", 4096),
        "store": False,
    }
    if model == DEFAULT_MODELS["grok"]:
        body["reasoning"] = {"effort": "low"}
    req = urllib.request.Request(
        "https://api.x.ai/v1/responses",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {config.get('api_key', '')}", "Content-Type": _CONTENT_TYPE_JSON},
    )
    try:
        with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT_SECONDS) as resp:
            data = json.load(resp)
        text = "".join(
            part["text"] for item in data["output"] if item.get("type") == "message"
            for part in item["content"] if part.get("type") == "output_text"
        )
        truncated = (data.get("incomplete_details") or {}).get("reason") == "max_output_tokens"
        if not text:
            raise ValueError("Grok returned no visible text")
        return text, None, truncated
    except urllib.error.HTTPError as e:
        return _err("_call_grok", _categorize_http_error("grok", e))
    except (urllib.error.URLError, TimeoutError) as e:
        return _err("_call_grok", network_error("grok", e))
    except (KeyError, TypeError, ValueError) as e:
        return _err("_call_grok", parse_error("grok", e))


def _call_deepseek(prompt: str | list[dict[str, str]], config: dict) -> tuple[str | None, ErrorInfo | None, bool]:
    """Call DeepSeek API — OpenAI-compatible endpoint.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    return _call_openai(prompt, config, base_url="https://api.deepseek.com/v1", provider="deepseek")


def _call_qwen(prompt: str | list[dict[str, str]], config: dict) -> tuple[str | None, ErrorInfo | None, bool]:
    """Call Qwen API (Alibaba Cloud DashScope) — OpenAI-compatible endpoint.

    Args:
        prompt: Either a string or a messages list
        config: Config dict with keys: api_key, model, max_tokens

    Returns:
        (content, error): content on success, error on failure (one is always None).
    """
    return _call_openai(prompt, config, base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1", provider="qwen")


def _get_gigachat_token(api_key: str) -> tuple[str | None, ErrorInfo | None]:
    """Exchange client credentials for GigaChat OAuth access token.

    Args:
        api_key: Pre-encoded authorization key from the GigaChat console

    Returns:
        (token, error): token on success, error on failure (one is always None).
    """
    url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": _CONTENT_TYPE_JSON,
        "RqUID": str(uuid.uuid4()),  # Unique request ID
    }
    # Use client credentials grant with scope
    headers["Authorization"] = f"Basic {api_key.strip()}"

    body = "scope=GIGACHAT_API_PERS"  # Personal API scope

    try:
        req = urllib.request.Request(url, data=body.encode(), headers=headers)
        with urllib.request.urlopen(req, timeout=_TOKEN_EXCHANGE_TIMEOUT_SECONDS) as resp:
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
                logger.warning(_GIGACHAT_AUTH_LOG, error.debug_message)
                return None, error
    except urllib.error.HTTPError as e:
        err = _categorize_http_error("gigachat", e)
        logger.warning(_GIGACHAT_AUTH_LOG, err.debug_message)
        return None, err
    except urllib.error.URLError as e:
        err = network_error("gigachat", e)
        logger.warning(_GIGACHAT_AUTH_LOG, err.debug_message)
        return None, err
    except (KeyError, json.JSONDecodeError) as e:
        err = parse_error("gigachat", e)
        logger.warning(_GIGACHAT_AUTH_LOG, err.debug_message)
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
    model = config.get("model") or DEFAULT_MODELS["gigachat"]
    max_tokens = config.get("max_tokens", 4096)

    # Get OAuth token (fetches a new token for each request)
    token, token_error = _get_gigachat_token(api_key)
    if token_error:
        return None, token_error, False

    messages = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]

    url = "https://api.giga.chat/v1/chat/completions"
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
        with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT_SECONDS) as resp:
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
