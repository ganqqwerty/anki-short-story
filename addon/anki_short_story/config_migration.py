"""Config version migration — deep-merges defaults and runs versioned schema changes.

Anki's ``getConfig()`` does a **shallow merge** of ``config.json`` (defaults)
with ``meta.json`` (user overrides) — top-level keys only.  When a new version
adds a nested key (e.g. ``tts.gemini``), users who already have a saved ``tts``
block silently lose the new default.

This module fixes that by deep-merging defaults into the user config at startup
and running a versioned migration chain for any structural changes.

Pure module — no ``aqt``/``anki`` imports.
"""

from __future__ import annotations

import copy
from typing import Any

CURRENT_CONFIG_VERSION = 1


def deep_merge(defaults: dict[str, Any], user: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge *user* config into *defaults*.

    - User values win for keys present in both.
    - Keys in *user* not in *defaults* are preserved (e.g. ``mappings``
      contains user-specific note type IDs).
    - Lists are replaced wholesale (not merged element-by-element).
    - Neither *defaults* nor *user* is mutated.

    Returns a new dict.
    """
    merged = copy.deepcopy(defaults)
    for key, value in user.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _remove_legacy_period(config: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Remove legacy period field — now using days_back only.

    If period exists but days_back doesn't, convert it to days_back first.

    Returns (modified_config, was_changed).
    """
    card_sel = config.get("card_selection", {})
    if "period" not in card_sel:
        return config, False

    # If period exists but days_back doesn't, convert it
    if "days_back" not in card_sel:
        period_to_days = {
            "today": 0,
            "yesterday": 1,
            "week": 6,
            "month": 29,
            "year": 364,
        }
        card_sel["days_back"] = period_to_days.get(card_sel["period"], 0)

    # Remove legacy field
    del card_sel["period"]

    return config, True


def migrate_config(
    user_config: dict[str, Any],
    defaults: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    """Deep-merge *defaults* into *user_config* and run versioned migrations.

    Returns ``(migrated_config, was_changed)`` so the caller only writes back
    when something actually changed.
    """
    # Convert legacy period to days_back BEFORE deep_merge
    # (otherwise defaults.days_back would overwrite the converted value)
    user_copy = copy.deepcopy(user_config)
    user_copy, period_converted = _remove_legacy_period(user_copy)

    merged = deep_merge(defaults, user_copy)
    version = merged.get("_config_version", 0)
    changed = merged != user_config or period_converted

    # --- versioned migration chain ---
    # v0 → v1: deep-merge alone is sufficient (no restructuring needed).
    # Future migrations go here:
    #   if version < 2:
    #       ... restructure something ...
    #       changed = True

    if version < CURRENT_CONFIG_VERSION:
        merged["_config_version"] = CURRENT_CONFIG_VERSION
        changed = True
    elif "_config_version" not in user_config:
        merged["_config_version"] = CURRENT_CONFIG_VERSION
        changed = True

    return merged, changed
