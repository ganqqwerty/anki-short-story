"""Build the initial state JSON for the settings Svelte UI.

Collects config, note types, LLM provider metadata, TTS provider metadata,
and addon info into a JSON blob embedded as window.__INITIAL_STATE__.

Note: Provider constants will be the canonical source after their respective
tab files are deleted (ai_tab in Phase 2, tts_tab in Phase 4).
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from ..model_defaults import ALTERNATIVE_MODELS, DEFAULT_MODELS

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# LLM provider metadata — canonical source (ai_tab.py will be deleted Phase 2)
# ---------------------------------------------------------------------------
PROVIDERS: dict[str, dict[str, Any]] = {
    "openai": {
        "label": "OpenAI",
        "api_key_label": "OpenAI API Key:",
        "default_model": DEFAULT_MODELS["openai"],
        "api_key_url": "https://platform.openai.com/api-keys",
        "pricing_url": "https://openai.com/api/pricing/",
        "supports_structured_output": True,
    },
    "gemini": {
        "label": "Gemini",
        "api_key_label": "Gemini API Key:",
        "default_model": DEFAULT_MODELS["gemini"],
        "api_key_url": "https://aistudio.google.com/apikey",
        "pricing_url": "https://ai.google.dev/pricing",
        "supports_structured_output": True,
    },
    "anthropic": {
        "label": "Anthropic",
        "api_key_label": "Anthropic API Key:",
        "default_model": DEFAULT_MODELS["anthropic"],
        "api_key_url": "https://console.anthropic.com/settings/keys",
        "pricing_url": "https://www.anthropic.com/pricing",
        "supports_structured_output": False,
    },
    "grok": {
        "label": "Grok (xAI)",
        "api_key_label": "Grok API Key:",
        "default_model": DEFAULT_MODELS["grok"],
        "api_key_url": "https://console.x.ai/",
        "pricing_url": "https://x.ai/api",
        "supports_structured_output": False,
    },
    "deepseek": {
        "label": "DeepSeek",
        "api_key_label": "DeepSeek API Key:",
        "default_model": DEFAULT_MODELS["deepseek"],
        "api_key_url": "https://platform.deepseek.com/",
        "pricing_url": "https://api-docs.deepseek.com/quick_start/pricing",
        "supports_structured_output": False,
    },
    "qwen": {
        "label": "Qwen (Alibaba Cloud)",
        "api_key_label": "Qwen API Key:",
        "default_model": DEFAULT_MODELS["qwen"],
        "api_key_url": "https://bailian.console.aliyun.com/?apiKey=1",
        "pricing_url": "https://www.alibabacloud.com/help/en/model-studio/developer-reference/qwen-vl-plus-api-pricing-details",
        "supports_structured_output": False,
    },
    "gigachat": {
        "label": "GigaChat (Sber)",
        "api_key_label": "GigaChat Authorization Key:",
        "default_model": DEFAULT_MODELS["gigachat"],
        "api_key_url": "https://developers.sber.ru/studio/workspaces",
        "pricing_url": "https://developers.sber.ru/portal/products/gigachat-api",
        "supports_structured_output": False,
    },
    "local": {
        "label": "Local (test server)",
        "api_key_label": "API Key (any value):",
        "default_model": DEFAULT_MODELS["local"],
        "api_key_url": "",
        "pricing_url": "",
        "supports_structured_output": True,
    },
}
PROVIDER_KEYS: list[str] = list(PROVIDERS.keys())

# ---------------------------------------------------------------------------
# TTS provider metadata — canonical source (tts_tab.py will be deleted Phase 4)
# ---------------------------------------------------------------------------
TTS_PROVIDERS: dict[str, dict[str, str]] = {
    "": {
        "label": "Disabled",
        "api_key_label": "API Key:",
        "default_model": "",
        "api_key_url": "",
        "pricing_url": "",
    },
    "openai": {
        "label": "OpenAI",
        "api_key_label": "OpenAI API Key:",
        "default_model": "gpt-4o-mini-tts",
        "api_key_url": "https://platform.openai.com/api-keys",
        "pricing_url": "https://openai.com/api/pricing/",
    },
    "elevenlabs": {
        "label": "ElevenLabs",
        "api_key_label": "ElevenLabs API Key:",
        "default_model": "eleven_multilingual_v2",
        "api_key_url": "https://elevenlabs.io/app/settings/api-keys",
        "pricing_url": "https://elevenlabs.io/pricing",
    },
    "gemini": {
        "label": "Gemini",
        "api_key_label": "Gemini API Key:",
        "default_model": "gemini-3.8-flash-tts",
        "api_key_url": "https://aistudio.google.com/apikey",
        "pricing_url": "https://ai.google.dev/pricing",
    },
}
TTS_PROVIDER_KEYS: list[str] = list(TTS_PROVIDERS.keys())


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_initial_state(config: dict[str, Any]) -> str:
    """Build a JSON string with initial state for the settings Svelte UI.

    Args:
        config: Current add-on config dict.

    Returns:
        JSON string with keys: config, note_types, providers, tts_providers,
        addon_dir, log_file_path, version.
    """
    from aqt import mw

    from .._version import __version__

    note_types = _build_note_types(mw)
    addon_dir, log_file_path = _build_paths(mw)

    state: dict[str, Any] = {
        "config": config,
        "note_types": note_types,
        "providers": _build_providers_list(),
        "tts_providers": _build_tts_providers_list(),
        "addon_dir": addon_dir,
        "log_file_path": log_file_path,
        "version": __version__,
    }
    return json.dumps(state)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_note_types(mw: Any) -> list[dict[str, Any]]:
    """Return list of {id, name, fields} for all note types in the collection."""
    if mw.col is None:
        return []
    from ..db_helpers import get_all_models, get_model_fields
    note_types: list[dict[str, Any]] = []
    for model_id, name in get_all_models(mw.col):
        try:
            fields = get_model_fields(mw.col, model_id)
        except KeyError:
            fields = []
        note_types.append({"id": model_id, "name": name, "fields": fields})
    return note_types


def _build_providers_list() -> list[dict[str, Any]]:
    """Return list of LLM provider dicts with 'key' field added."""
    return [
        {"key": key, **meta, "models": [meta["default_model"], *ALTERNATIVE_MODELS.get(key, [])]}
        for key, meta in PROVIDERS.items()
    ]


def _build_tts_providers_list() -> list[dict[str, str]]:
    """Return list of TTS provider dicts with 'key' field added."""
    return [{"key": k, **v} for k, v in TTS_PROVIDERS.items()]


def _build_paths(mw: Any) -> tuple[str, str]:
    """Return (addon_dir, log_file_path) strings."""
    try:
        addon = mw.addonManager.addonFromModule(__name__)
        addon_dir = mw.addonManager.addonsFolder(addon)
        log_file_path = os.path.join(addon_dir, "anki_short_story.log")
        return addon_dir, log_file_path
    except Exception:
        return "", ""
