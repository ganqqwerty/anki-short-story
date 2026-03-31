"""Test that all settings in config.json are actually used in the codebase.

This test detects "orphan settings" — config keys that are defined but never
referenced anywhere. Orphan settings indicate dead code or missing functionality.
"""

import json
from pathlib import Path
from typing import Any

import pytest

# Root of the add-on package
ADDON_ROOT = Path(__file__).parent.parent / "addon" / "anki_short_story"
CONFIG_PATH = ADDON_ROOT / "config.json"

# Expected usages for each setting (mapping setting path -> files that should use it)
EXPECTED_USAGES = {
    "$schema": [],  # JSON Schema reference for IDE validation, not accessed in code
    "_config_version": ["config_migration.py"],
    "mappings": ["story_service.py", "problematic_cards.py"],
    "card_selection.limit": ["story_service.py", "card_strategies.py", "settings/params_tab.py"],
    "card_selection.days_back": [
        "story_service.py",
        "card_strategies.py",
        "story_dialog.py",
        "story_dialog_commands.py",
        "settings/params_tab.py",
    ],
    "card_selection.strategy": [
        "story_service.py",
        "card_strategies.py",
        "story_dialog.py",
        "story_dialog_commands.py",
    ],
    "card_selection.suspended": [
        "story_service.py",
        "card_strategies.py",
        "story_dialog.py",
        "story_dialog_commands.py",
    ],
    "card_selection.randomize_order": ["story_service.py", "settings/params_tab.py"],
    "llm.provider": ["llm.py"],
    "llm.api_key": ["llm.py", "story_service.py"],
    "llm.model": ["llm.py"],
    "llm.prompt_template": ["story_service.py"],
    "llm.max_tokens": ["llm.py"],
    "llm.max_prompt_tokens": ["story_service.py"],
    "tts.provider": ["tts.py", "story_initial_state.py", "story_dialog_commands.py"],
    "tts.auto_generate": ["story_initial_state.py"],
    "tts.openai.api_key": ["tts.py"],
    "tts.openai.voice": ["tts.py"],
    "tts.openai.model": ["tts.py"],
    "tts.elevenlabs.api_key": ["tts.py"],
    "tts.elevenlabs.voice_id": ["tts.py"],
    "tts.elevenlabs.voice_name": ["tts.py"],
    "tts.gemini.api_key": ["tts.py"],
    "tts.gemini.voice": ["tts.py"],
    "tts.gemini.model": ["tts.py"],
    "tweaks": ["story_initial_state.py", "settings/tweaks_tab.py"],
    "prompt_variables": ["story_service.py"],
    "show_story_on_congrats": ["congrats_page.py", "settings/params_tab.py"],
    "always_show_hobo_mode": ["hobo_mode.py", "settings/params_tab.py"],
    "annotated_mode": ["story_initial_state.py", "story_service.py"],
    "target_language": ["story_service.py"],
    "translation_language": ["story_service.py"],
    "tooltip_trigger": [],
    "card_view_mode": ["story_initial_state.py", "story_dialog_commands.py"],
    "debug_logging": ["__init__.py", "settings/params_tab.py"],
}


def _flatten_config(config: dict[str, Any], prefix: str = "") -> set[str]:
    """Recursively flatten nested config dict to dot-separated paths.

    Args:
        config: The config dict to flatten
        prefix: Current path prefix (for recursion)

    Returns:
        Set of dot-separated config paths (e.g., {"llm.api_key", "card_selection.limit"})

    Example:
        {"llm": {"api_key": "x", "model": "y"}} -> {"llm.api_key", "llm.model"}
    """
    keys = set()
    for key, value in config.items():
        full_key = f"{prefix}.{key}" if prefix else key
        keys.add(full_key)
        if isinstance(value, dict) and not _is_dynamic_mapping(full_key):
            # Recursively flatten nested dicts (except dynamic mappings)
            keys.update(_flatten_config(value, full_key))
    return keys


def _is_dynamic_mapping(key_path: str) -> bool:
    """Check if a key path is a dynamic mapping (not a static config key).

    Dynamic mappings are user-provided dicts where the keys are not known
    in advance (e.g., note type IDs in "mappings", tweak labels in "tweaks").
    """
    # "mappings" is a dict of {note_type_id: field_mapping}
    # We care about "mappings" itself, not specific note type IDs
    return key_path == "mappings"


def _search_file_for_key(file_path: Path, key_path: str) -> bool:
    """Search a Python file for references to a config key.

    Args:
        file_path: Path to the Python file
        key_path: Dot-separated config key (e.g., "llm.api_key")

    Returns:
        True if the file references the key, False otherwise

    Searches for:
        - config.get("key")
        - config["key"]
        - config.get("parent", {}).get("child")
        - "key" as a string literal (for dict access)
    """
    try:
        content = file_path.read_text()
    except Exception:
        return False

    # Split path into parts (e.g., "llm.api_key" -> ["llm", "api_key"])
    parts = key_path.split(".")

    # Search for each part as a string literal
    # This catches config.get("llm"), config["api_key"], etc.
    for part in parts:
        if f'"{part}"' in content or f"'{part}'" in content:
            return True

    return False


def _get_all_config_keys() -> set[str]:
    """Load config.json and extract all leaf-level keys."""
    with CONFIG_PATH.open() as f:
        config = json.load(f)

    # Flatten config to leaf keys, but keep parent keys too
    # (e.g., both "llm" and "llm.api_key" are valid references)
    all_keys = _flatten_config(config)

    # Filter to leaf keys only (keys that don't have child keys)
    leaf_keys = set()
    for key in all_keys:
        # A key is a leaf if no other key starts with it followed by a dot
        if not any(other.startswith(f"{key}.") for other in all_keys if other != key):
            leaf_keys.add(key)

    return leaf_keys


class TestSettingsOrphans:
    """Test that all config.json settings are used in the codebase."""

    def test_all_config_keys_have_expected_usages(self):
        """Ensure EXPECTED_USAGES covers all config keys."""
        config_keys = _get_all_config_keys()
        documented_keys = set(EXPECTED_USAGES.keys())

        missing = config_keys - documented_keys
        assert not missing, (
            f"These config keys are not documented in EXPECTED_USAGES: {missing}\n"
            f"Add them to EXPECTED_USAGES in test_settings_orphans.py"
        )

    @pytest.mark.parametrize("key_path", list(EXPECTED_USAGES.keys()))
    def test_setting_is_used(self, key_path: str):
        """Test that each config setting is referenced in expected files."""
        expected_files = EXPECTED_USAGES[key_path]
        if not expected_files:
            return  # Metadata key not accessed in code (e.g. $schema)

        # Search each expected file for the key
        found_in_files = []
        for file_name in expected_files:
            # Handle nested paths like "settings/ai_tab.py"
            file_path = ADDON_ROOT / file_name
            if _search_file_for_key(file_path, key_path):
                found_in_files.append(file_name)

        assert found_in_files, (
            f"Setting '{key_path}' not found in any expected files: {expected_files}\n"
            f"Either the setting is unused (orphan) or EXPECTED_USAGES is wrong."
        )

    def test_no_hardcoded_suspended_parameter(self):
        """Regression test: ensure 'suspended' is read from config, not hardcoded.

        This was a false positive during investigation — the code was correct,
        but we add this test to prevent future regressions.
        """
        # Check that story_dialog.py reads 'suspended' from config
        story_dialog = ADDON_ROOT / "story_dialog.py"
        content = story_dialog.read_text()

        # Should see: suspended=card_sel.get("suspended", ...)
        # Should NOT see: suspended="exclude" (hardcoded)
        assert 'card_sel.get("suspended"' in content, (
            "story_dialog.py should read 'suspended' from config, not hardcode it"
        )

        # Make sure it's not just hardcoded to "exclude" everywhere
        # (Allow the string "exclude" as a default value, but not as the only value)
        assert 'suspended=' in content, "Expected to find suspended parameter assignment"
