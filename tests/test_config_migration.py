"""Tests for config_migration.py — deep_merge and migrate_config."""

import copy

from anki_short_story.config_migration import (
    CURRENT_CONFIG_VERSION,
    deep_merge,
    migrate_config,
)


# ---------------------------------------------------------------------------
# deep_merge
# ---------------------------------------------------------------------------
class TestDeepMerge:
    def test_empty_user_returns_defaults(self) -> None:
        defaults = {"a": 1, "b": {"c": 2}}
        result = deep_merge(defaults, {})
        assert result == defaults

    def test_flat_override(self) -> None:
        defaults = {"a": 1, "b": 2}
        user = {"b": 99}
        result = deep_merge(defaults, user)
        assert result == {"a": 1, "b": 99}

    def test_nested_merge_partial_dict(self) -> None:
        defaults = {"llm": {"provider": "openai", "model": "gpt-4o-mini", "max_tokens": 1000}}
        user = {"llm": {"api_key": "sk-xxx", "model": "gpt-4o"}}
        result = deep_merge(defaults, user)
        assert result == {
            "llm": {
                "provider": "openai",
                "model": "gpt-4o",
                "max_tokens": 1000,
                "api_key": "sk-xxx",
            }
        }

    def test_deep_nesting(self) -> None:
        defaults = {"tts": {"openai": {"voice": "alloy", "model": "tts-1"}}}
        user = {"tts": {"openai": {"voice": "nova"}}}
        result = deep_merge(defaults, user)
        assert result == {"tts": {"openai": {"voice": "nova", "model": "tts-1"}}}

    def test_user_keys_not_in_defaults_preserved(self) -> None:
        defaults = {"a": 1}
        user = {"a": 1, "mappings": {"12345": {"target_word": "Front"}}}
        result = deep_merge(defaults, user)
        assert result["mappings"] == {"12345": {"target_word": "Front"}}

    def test_list_replacement(self) -> None:
        defaults = {"tweaks": [{"label": "A", "prompt": "a"}]}
        user = {"tweaks": [{"label": "B", "prompt": "b"}, {"label": "C", "prompt": "c"}]}
        result = deep_merge(defaults, user)
        assert result["tweaks"] == user["tweaks"]

    def test_inputs_not_mutated(self) -> None:
        defaults = {"llm": {"provider": "openai", "model": "gpt-4o-mini"}}
        user = {"llm": {"model": "gpt-4o"}}
        defaults_copy = copy.deepcopy(defaults)
        user_copy = copy.deepcopy(user)
        deep_merge(defaults, user)
        assert defaults == defaults_copy
        assert user == user_copy

    def test_empty_defaults(self) -> None:
        user = {"a": 1, "b": {"c": 2}}
        result = deep_merge({}, user)
        assert result == user

    def test_both_empty(self) -> None:
        result = deep_merge({}, {})
        assert result == {}


# ---------------------------------------------------------------------------
# migrate_config
# ---------------------------------------------------------------------------
class TestMigrateConfig:
    def test_fresh_install_no_version_stamps_current(self) -> None:
        defaults = {"_config_version": 1, "a": 1}
        user: dict = {}
        migrated, changed = migrate_config(user, defaults)
        assert migrated["_config_version"] == CURRENT_CONFIG_VERSION
        assert changed is True

    def test_already_current_no_change(self) -> None:
        config = {"_config_version": CURRENT_CONFIG_VERSION, "a": 1}
        defaults = {"_config_version": CURRENT_CONFIG_VERSION, "a": 1}
        migrated, changed = migrate_config(config, defaults)
        assert changed is False
        assert migrated == config

    def test_new_nested_key_picked_up(self) -> None:
        defaults = {
            "_config_version": 1,
            "tts": {
                "provider": "",
                "openai": {"voice": "alloy"},
                "gemini": {"voice": "Kore"},
            },
        }
        user = {
            "_config_version": 1,
            "tts": {"provider": "openai", "openai": {"voice": "nova"}},
        }
        migrated, changed = migrate_config(user, defaults)
        assert changed is True
        assert migrated["tts"]["gemini"] == {"voice": "Kore"}
        assert migrated["tts"]["openai"] == {"voice": "nova"}
        assert migrated["tts"]["provider"] == "openai"

    def test_real_world_old_card_selection_missing_strategy(self) -> None:
        defaults = {
            "_config_version": 1,
            "card_selection": {
                "limit": 10,
                "days_back": 0,
                "strategy": "most_fails",
                "suspended": "exclude",
            },
        }
        user = {
            "card_selection": {"limit": 15, "days_back": 3},
        }
        migrated, changed = migrate_config(user, defaults)
        assert changed is True
        assert migrated["card_selection"]["limit"] == 15
        assert migrated["card_selection"]["days_back"] == 3
        assert migrated["card_selection"]["strategy"] == "most_fails"
        assert "period" not in migrated["card_selection"]
        assert migrated["_config_version"] == CURRENT_CONFIG_VERSION

    def test_version_zero_upgraded(self) -> None:
        defaults = {"_config_version": 1, "a": 1}
        user = {"_config_version": 0, "a": 1}
        migrated, changed = migrate_config(user, defaults)
        assert migrated["_config_version"] == CURRENT_CONFIG_VERSION
        assert changed is True

    def test_user_mappings_preserved(self) -> None:
        defaults = {"_config_version": 1, "mappings": {}}
        user = {
            "_config_version": 1,
            "mappings": {"99999": {"target_word": "Front"}},
        }
        migrated, changed = migrate_config(user, defaults)
        assert migrated["mappings"] == {"99999": {"target_word": "Front"}}

    def test_legacy_period_removed_when_days_back_exists(self) -> None:
        """Legacy period field should be removed if days_back exists."""
        defaults = {"_config_version": 1, "card_selection": {"days_back": 0}}
        user = {
            "_config_version": 1,
            "card_selection": {"period": "week", "days_back": 6},
        }
        migrated, changed = migrate_config(user, defaults)
        assert changed is True
        assert "period" not in migrated["card_selection"]
        assert migrated["card_selection"]["days_back"] == 6

    def test_legacy_period_converted_when_days_back_missing(self) -> None:
        """Legacy period should be converted to days_back if days_back is missing."""
        defaults = {"_config_version": 1, "card_selection": {"days_back": 0}}
        user = {
            "_config_version": 1,
            "card_selection": {"period": "week"},
        }
        migrated, changed = migrate_config(user, defaults)
        assert changed is True
        assert "period" not in migrated["card_selection"]
        assert migrated["card_selection"]["days_back"] == 6  # week → 6

    def test_legacy_period_conversion_all_values(self) -> None:
        """Test all period values convert correctly."""
        defaults = {"_config_version": 1, "card_selection": {"days_back": 0}}

        test_cases = [
            ("today", 0),
            ("yesterday", 1),
            ("week", 6),
            ("month", 29),
            ("year", 364),
        ]

        for period, expected_days in test_cases:
            user = {
                "_config_version": 1,
                "card_selection": {"period": period},
            }
            migrated, changed = migrate_config(user, defaults)
            assert migrated["card_selection"]["days_back"] == expected_days
            assert "period" not in migrated["card_selection"]

    def test_no_period_field_no_change(self) -> None:
        """If there's no period field, migration should not add it."""
        defaults = {"_config_version": 1, "card_selection": {"days_back": 0}}
        user = {
            "_config_version": 1,
            "card_selection": {"days_back": 5},
        }
        migrated, changed = migrate_config(user, defaults)
        # Changed because of version stamp, but period should not appear
        assert "period" not in migrated["card_selection"]
        assert migrated["card_selection"]["days_back"] == 5
