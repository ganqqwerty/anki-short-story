"""Build initial state JSON for the story Svelte UI.

Pure-layer module — no aqt/anki imports at module level. The caller
(story_dialog.py, UI layer) passes runtime values like is_dark_mode.
"""

from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


def _hobo_language_error_state(error: str, active: bool, reason: str) -> dict[str, Any]:
    """Return a consistent Hobo error payload for missing prompt-level language settings."""
    return {
        "active": active,
        "reason": reason,
        "prompt": f"{error}\n\nOpen Settings -> Prompt to fill in both language fields.",
        "provider_urls": [],
        "prompt_too_long": False,
        "prompt_length": 0,
        "video_url": "https://www.youtube.com/embed/dQw4w9WgXcQ",
    }


def build_story_initial_state(
    cards: list[dict[str, Any]],
    config: dict[str, Any],
    unmapped_note_types: list[str],
    is_dark_mode: bool,
    fsrs_enabled: bool,
) -> str:
    """Return JSON string for the story Svelte app's window.__INITIAL_STATE__.

    Args:
        cards: Card dicts from get_cards_for_story_with_strategy().
        config: Full add-on config dict.
        unmapped_note_types: Note type names without field mappings.
        is_dark_mode: Whether Anki is using dark theme.
        fsrs_enabled: Whether FSRS is enabled for the deck.

    Returns:
        JSON string safe for embedding in a <script> tag.
    """
    from . import hobo_mode as _hobo
    from ._version import __version__

    # --- Card data ---
    cards_data = [
        {
            "card_id": c["card_id"],
            "word": c["word"],
            "definition": c["definition"],
            "sentence": c.get("sentence", ""),
            "again_count": c["again_count"],
        }
        for c in cards
    ]

    # --- Config subset ---
    card_sel = config.get("card_selection", {})
    tts_config = config.get("tts", {})
    tts_provider = tts_config.get("provider", "")
    tts_has_key = (
        bool(tts_config.get(tts_provider, {}).get("api_key", ""))
        if tts_provider
        else False
    )

    story_config = {
        "card_view_mode": config.get("card_view_mode", "compact"),
        "clickable_words": not config.get("annotated_mode", False),
        "debug_mode": bool(config.get("debug_logging", False)),
        "annotated_mode": bool(config.get("annotated_mode", False)),
        "target_language": config.get("target_language", ""),
        "translation_language": config.get("translation_language", ""),
        "tooltip_trigger": config.get("tooltip_trigger", "click"),
        "tts_configured": bool(tts_provider and tts_has_key),
        "tts_auto_generate": tts_config.get("auto_generate", True),
        "card_selection": {
            "strategy": card_sel.get("strategy", "most_fails"),
            "days_back": card_sel.get("days_back", 0),
            "suspended": card_sel.get("suspended", "exclude"),
            "limit": card_sel.get("limit", 10),
            "randomize_order": card_sel.get("randomize_order", True),
        },
    }

    # --- Hobo mode ---
    hobo_state = _hobo.is_hobo_mode_active(config)
    hobo_data: dict[str, Any] = {
        "active": hobo_state.active,
        "reason": hobo_state.reason,
        "prompt": "",
        "provider_urls": [],
        "prompt_too_long": False,
        "prompt_length": 0,
        "video_url": "https://www.youtube.com/embed/dQw4w9WgXcQ",
    }

    if hobo_state.active:
        hobo_data = _build_hobo_state(cards, config, hobo_state)

    # --- Tweaks (only for normal mode) ---
    tweaks = config.get("tweaks", []) if not hobo_state.active else []

    state: dict[str, Any] = {
        "cards": cards_data,
        "tweaks": tweaks,
        "config": story_config,
        "hobo_mode": hobo_data,
        "fsrs_enabled": fsrs_enabled,
        "unmapped_note_types": unmapped_note_types,
        "is_dark_mode": is_dark_mode,
        "version": __version__,
    }

    return json.dumps(state)


def default_initial_state(
    is_dark_mode: bool = False,
    version: str = "",
) -> dict[str, Any]:
    """Return a safe fallback initial state when build_story_initial_state fails."""
    return {
        "cards": [],
        "tweaks": [],
        "config": {
            "card_view_mode": "compact",
            "clickable_words": True,
            "debug_mode": False,
            "annotated_mode": False,
            "target_language": "",
            "translation_language": "",
            "tooltip_trigger": "click",
            "tts_configured": False,
            "tts_auto_generate": True,
            "card_selection": {
                "strategy": "most_fails",
                "days_back": 0,
                "suspended": "exclude",
                "limit": 10,
                "randomize_order": True,
            },
        },
        "hobo_mode": {
            "active": False,
            "reason": "",
            "prompt": "",
            "provider_urls": [],
            "prompt_too_long": False,
            "prompt_length": 0,
            "video_url": "",
        },
        "fsrs_enabled": False,
        "unmapped_note_types": [],
        "is_dark_mode": is_dark_mode,
        "version": version,
    }


def _build_hobo_state(
    cards: list[dict[str, Any]],
    config: dict[str, Any],
    hobo_state: Any,
) -> dict[str, Any]:
    """Build the hobo_mode sub-object for initial state."""
    from . import hobo_mode as _hobo
    from .story_service import (
        DEFAULT_PROMPT,
        get_language_settings_error,
        render_story_prompt,
    )

    language_error = get_language_settings_error(config)
    if language_error is not None:
        return _hobo_language_error_state(language_error, hobo_state.active, hobo_state.reason)

    template_str = config.get("llm", {}).get("prompt_template", "")
    if not template_str:
        template_str = DEFAULT_PROMPT

    rendered_prompt = render_story_prompt(
        cards,
        template_str,
        config=config,
    )

    if not rendered_prompt:
        rendered_prompt = (
            "Error: Invalid prompt template. Please check your settings.\n\n"
            "Your template has syntax errors or uses undefined variables. "
            "Go to Settings > AI tab to fix your prompt template."
        )
        provider_urls: list[Any] = []
        prompt_too_long = False
        prompt_length = 0
    elif not cards:
        rendered_prompt = (
            "No cards available matching your filters.\n\n"
            "Try adjusting the card selection settings:\n"
            "- Increase 'Days back' to include more cards\n"
            "- Change strategy to 'most_fails'\n"
            "- Enable 'Include' for suspended cards"
        )
        provider_urls = []
        prompt_too_long = False
        prompt_length = 0
    else:
        provider_urls = [
            {
                "name": p.name,
                "url": p.url,
                "supports_prefill": p.supports_prefill,
                "prefilled_url": p.prefilled_url,
            }
            for p in _hobo.generate_provider_urls(rendered_prompt)
        ]
        prompt_too_long, prompt_length = _hobo.is_prompt_too_long(rendered_prompt)

    return {
        "active": hobo_state.active,
        "reason": hobo_state.reason,
        "prompt": rendered_prompt,
        "provider_urls": provider_urls,
        "prompt_too_long": prompt_too_long,
        "prompt_length": prompt_length,
        "video_url": "https://www.youtube.com/embed/dQw4w9WgXcQ",
    }
