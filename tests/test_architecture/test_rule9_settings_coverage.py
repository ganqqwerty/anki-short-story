"""Architecture Rule 9: All settings must be used, no orphans allowed.

Every setting defined in config.json must be referenced somewhere in the
codebase. This prevents config bloat from dead settings.

Also checks the reverse: code should not access non-existent settings
(catches typos like config["click able_words"]).
"""

import json
import re
from pathlib import Path
from typing import Any

from .conftest import ADDON_DIR

CONFIG_PATH = ADDON_DIR / "config.json"

# Settings that are intentionally not directly accessed in code
# (e.g., used only by Anki's config UI or migration logic)
IGNORED_SETTINGS = {
    "_config_version",  # Only used by config_migration.py
    "$schema",          # JSON Schema reference for IDE validation
    "tooltip_trigger",  # Used only in Svelte annotated-tab component
}


def _flatten_config(config: dict[str, Any], prefix: str = "") -> set[str]:
    """Recursively flatten nested config dict to leaf-level dot-separated paths.

    Args:
        config: The config dict to flatten
        prefix: Current path prefix (for recursion)

    Returns:
        Set of dot-separated config paths (e.g., {"llm.api_key", "card_selection.limit"})

    Only returns leaf-level keys (keys with no children).
    Handles dynamic mappings like "mappings" and "tweaks" specially.
    """
    leaves = set()
    for key, value in config.items():
        full_key = f"{prefix}.{key}" if prefix else key

        # Special handling for dynamic mappings
        if _is_dynamic_mapping(full_key):
            # For dynamic mappings, the parent key is the leaf
            leaves.add(full_key)
            continue

        # If value is a dict, recurse
        if isinstance(value, dict):
            child_leaves = _flatten_config(value, full_key)
            if child_leaves:
                # Has children, so this is not a leaf
                leaves.update(child_leaves)
            else:
                # Empty dict, treat as leaf
                leaves.add(full_key)
        else:
            # Non-dict values are leaves
            leaves.add(full_key)

    return leaves


def _is_dynamic_mapping(key_path: str) -> bool:
    """Check if a key path is a dynamic mapping (not a static config key).

    Dynamic mappings are user-provided dicts where the keys are not known
    in advance:
    - "mappings": dict of {note_type_id: field_mapping}
    - "tweaks": array of tweak objects (not a dict, but similar concept)
    """
    return key_path in {"mappings", "tweaks"}


def _search_codebase_for_key(key_path: str) -> list[Path]:
    """Search all Python files for references to a config key.

    Args:
        key_path: Dot-separated config key (e.g., "llm.api_key")

    Returns:
        List of files that reference this key
    """
    # Split into parts (e.g., "llm.api_key" -> ["llm", "api_key"])
    parts = key_path.split(".")

    matches: list[Path] = []

    # Search all .py files in addon/
    for py_file in ADDON_DIR.rglob("*.py"):
        # Skip vendor directory
        if "vendor" in py_file.parts:
            continue

        try:
            content = py_file.read_text()
        except Exception:
            continue

        # Check if any part of the key appears as a string literal
        for part in parts:
            # Look for the part as a quoted string
            if f'"{part}"' in content or f"'{part}'" in content:
                matches.append(py_file)
                break

    return matches


def _extract_config_accesses(py_file: Path) -> set[str]:
    """Extract all config key access patterns from a Python file.

    Returns:
        Set of config keys accessed (e.g., {"llm", "api_key", "card_selection"})

    This is a simple heuristic — looks for strings that appear after:
    - config.get("...")
    - config["..."]
    - .get("...")
    """
    try:
        content = py_file.read_text()
    except Exception:
        return set()

    # Pattern: config.get("key") or config["key"] or .get("key")
    # Also catches: card_sel.get("suspended"), llm_cfg.get("provider"), etc.
    # We want to be permissive to catch potential typos
    pattern = r'''(?:config|[a-z_]+)(?:\.get\(|)\["']([a-z_]+)["']'''
    matches = re.findall(pattern, content)
    return set(matches)


def test_all_settings_are_used():
    """Every config.json setting must be referenced in at least one Python file."""
    # Load config.json
    with CONFIG_PATH.open() as f:
        config = json.load(f)

    # Get all leaf-level settings
    all_settings = _flatten_config(config)

    # Check each setting
    orphans = []
    for setting in all_settings:
        if setting in IGNORED_SETTINGS:
            continue

        # Search codebase for this setting
        files = _search_codebase_for_key(setting)
        if not files:
            orphans.append(setting)

    assert not orphans, (
        f"Found {len(orphans)} orphan settings (defined but never used):\n"
        + "\n".join(f"  - {s}" for s in sorted(orphans))
        + "\n\nEither remove these settings from config.json or add code that uses them."
    )


def test_no_settings_access_undocumented_keys():
    """Code should not access config keys that don't exist in config.json.

    This catches typos like:
    - config.get("click able_words")  # Should be "clickable_words_in_story"
    - config["card_limit"]            # Should be "card_selection.limit"
    """
    # Load config.json
    with CONFIG_PATH.open() as f:
        config = json.load(f)

    # Get all valid keys (including intermediate keys, not just leaves)
    all_valid_keys = _get_all_config_keys(config)

    # Well-known keys that are allowed even if not in config.json
    # (used for backwards compatibility, optional features, etc.)
    ALLOWED_EXTRA_KEYS = {
        "config",  # The config dict itself
        "llm",  # Parent keys are OK
        "card_selection",
        "tts",
        "openai",
        "gemini",
        "anthropic",
        "elevenlabs",
        "mappings",
        "tweaks",
        "label",  # Tweak object fields
        "prompt",
        "target_word",  # Field mapping values
        "definition",
        "target_sentence",
        "voice",  # TTS fields
        "voice_id",
        "voice_name",
    }

    # Collect all config accesses from codebase
    accessed_keys: set[str] = set()
    for py_file in ADDON_DIR.rglob("*.py"):
        if "vendor" in py_file.parts:
            continue
        accessed_keys.update(_extract_config_accesses(py_file))

    # Check for undocumented accesses
    undocumented = accessed_keys - all_valid_keys - ALLOWED_EXTRA_KEYS
    undocumented = {k for k in undocumented if not k.startswith("_")}  # Ignore private keys

    # Filter out common false positives (generic names that happen to appear in code)
    FALSE_POSITIVES = {"name", "id", "model", "key", "value", "data", "result", "error"}
    undocumented -= FALSE_POSITIVES

    assert not undocumented, (
        f"Found {len(undocumented)} config accesses to keys not in config.json:\n"
        + "\n".join(f"  - {k}" for k in sorted(undocumented))
        + "\n\nThis may indicate typos or missing config keys."
    )


def _get_all_config_keys(config: dict[str, Any], prefix: str = "") -> set[str]:
    """Get all config keys at all levels (not just leaves).

    Args:
        config: The config dict
        prefix: Current path prefix (for recursion)

    Returns:
        Set of all config keys (parents and leaves)

    Example:
        {"llm": {"api_key": "x"}} -> {"llm", "api_key", "llm.api_key"}
    """
    keys = set()
    for key, value in config.items():
        full_key = f"{prefix}.{key}" if prefix else key

        # Add the key itself
        keys.add(key)  # Just the leaf part (e.g., "api_key")

        # If it's a dict and not a dynamic mapping, recurse
        if isinstance(value, dict) and not _is_dynamic_mapping(full_key):
            keys.update(_get_all_config_keys(value, full_key))

    return keys
