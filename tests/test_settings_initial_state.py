from __future__ import annotations

import json
from unittest.mock import MagicMock, patch


def test_build_note_types_returns_empty_list_without_collection():
    from anki_short_story.settings.initial_state import _build_note_types

    mw = MagicMock()
    mw.col = None

    assert _build_note_types(mw) == []


def test_build_note_types_handles_missing_model_fields():
    from anki_short_story.settings.initial_state import _build_note_types

    mw = MagicMock()
    mw.col = MagicMock()

    with (
        patch("anki_short_story.db_helpers.get_all_models", return_value=[(1, "Basic")]),
        patch("anki_short_story.db_helpers.get_model_fields", side_effect=KeyError("missing")),
    ):
        note_types = _build_note_types(mw)

    assert note_types == [{"id": 1, "name": "Basic", "fields": []}]


def test_build_paths_returns_empty_strings_on_error():
    from anki_short_story.settings.initial_state import _build_paths

    mw = MagicMock()
    mw.addonManager.addonFromModule.side_effect = RuntimeError("boom")

    assert _build_paths(mw) == ("", "")


def test_build_initial_state_serializes_expected_metadata():
    from anki_short_story.settings.initial_state import build_initial_state

    config = {"llm": {"provider": "openai"}}

    with (
        patch("anki_short_story.settings.initial_state._build_note_types", return_value=[]),
        patch("anki_short_story.settings.initial_state._build_paths", return_value=("/tmp/addon", "/tmp/addon/anki_short_story.log")),
    ):
        state = json.loads(build_initial_state(config))

    assert state["config"] == config
    assert state["addon_dir"] == "/tmp/addon"
    assert state["log_file_path"] == "/tmp/addon/anki_short_story.log"
    assert state["providers"]
    assert state["tts_providers"]
