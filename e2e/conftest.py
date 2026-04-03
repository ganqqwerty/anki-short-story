"""E2E test conftest — initializes real Anki runtime via aqt._run(exec=False).

Requires Anki's uv (has aqt, anki, PyQt6). Tests skip automatically when
running outside Anki's uv environment.

Key design:
  - ANKI_BASE env var points to an isolated temp directory per session.
  - The addon is symlinked as ANKI_BASE/addons21/1000000001.
  - Anki loads it via __import__("1000000001"), so addonManager uses "1000000001"
    as the config key.
  - After _run(), we alias sys.modules["anki_short_story.*"] = sys.modules["1000000001.*"]
    so test imports like `from anki_short_story.story_dialog import ...` resolve
    to the same module objects Anki loaded — keeping __name__ as "1000000001.*"
    and therefore config reads/writes use the correct "1000000001" key.
  - mw is hidden after initialization to prevent the user from accidentally
    closing the window and corrupting the test session.
"""

import importlib
import os
import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest

# Skip entire e2e suite if not running inside Anki's uv
pytest.importorskip("aqt")
pytest.importorskip("anki.collection")

ADDON_DIR = Path(__file__).parent.parent / "addon" / "anki_short_story"
ADDON_NUMERIC_ID = "1000000001"


def _default_config() -> dict:
    return {
        "_config_version": 1,
        "mappings": {},
        "llm": {
            "provider": "openai",
            "api_key": "e2e-test-key",
            "model": "gpt-4o-mini",
            "prompt_template": (
                "Write a story with: {% for c in cards %}{{c.word}} {% endfor %}"
            ),
            "max_tokens": 100,
        },
        "card_selection": {
            "limit": 10,
            "days_back": 0,
            "strategy": "most_fails",
            "suspended": "exclude",
            "randomize_order": False,
        },
        "tts": {"provider": "", "openai": {}, "elevenlabs": {}, "gemini": {}},
        "prompt_variables": [],
        "show_story_on_congrats": False,  # don't auto-open during tests
        "always_show_hobo_mode": False,
        "clickable_words_in_story": True,
        "annotated_mode": False,
        "target_language": "",
        "translation_language": "",
        "tooltip_trigger": "click",
        "tweaks": [{"label": "Shorter", "prompt": "Make it shorter"}],
        "debug_logging": False,
    }


@pytest.fixture(scope="session")
def anki_base(tmp_path_factory):
    """Isolated temp Anki base directory with add-on symlinked."""
    base = tmp_path_factory.mktemp("anki_base")
    addons = base / "addons21"
    addons.mkdir()
    # Symlink addon under its numeric ID — this is how Anki loads it.
    (addons / ADDON_NUMERIC_ID).symlink_to(ADDON_DIR.resolve())
    os.environ["ANKI_BASE"] = str(base)
    yield base
    # Cleanup handled by tmp_path_factory


@pytest.fixture(scope="session")
def anki_app(anki_base, qapp):
    """Initialize real Anki runtime without entering the event loop.

    - ANKI_BASE points to the isolated temp dir.
    - The add-on is loaded by Anki via __import__("1000000001").
    - After startup, aliases sys.modules["anki_short_story.*"] to the same
      module objects so test code can use the friendly package name.
    - mw is hidden to prevent accidental user interaction during test runs.
    """
    import aqt
    from aqt.profiles import ProfileManager
    from PyQt6.QtWidgets import QApplication

    def _skip_lang_dialog(self, idx: int) -> None:
        """Bypass the language-selection dialog on first run.

        The real setDefaultLang shows a modal dialog then calls setLang(code),
        which writes to pm.meta["defaultLang"]. Without that write,
        setupLangAndBackend reads None and crashes. We replicate the write
        directly without showing any UI.
        """
        self.meta["defaultLang"] = "en_US"

    with patch.object(ProfileManager, "setDefaultLang", _skip_lang_dialog):
        aqt._run(exec=False, argv=["anki"])

    # Process events until mw.col is available (profile loaded + collection open)
    for _ in range(200):  # up to 4 s
        QApplication.processEvents()
        time.sleep(0.02)
        if aqt.mw and aqt.mw.col is not None:
            break
    else:
        pytest.fail("Anki did not finish initializing within 4s (mw.col is None)")

    # Hide the main window so the user cannot accidentally close it during tests.
    # Child dialogs (SettingsDialog, StoryWebDialog) are still shown/usable.
    aqt.mw.hide()

    # Eagerly import key addon modules via the NUMERIC path so they are cached in
    # sys.modules["1000000001.*"] BEFORE the alias loop runs.
    #
    # Why: lazily-imported modules (not imported during _run()) get imported fresh
    # under the "anki_short_story.*" namespace when test code first imports them,
    # giving them __name__ = "anki_short_story.X".  addonFromModule(__name__) then
    # returns "anki_short_story" instead of "1000000001", causing writeConfig/
    # getConfig to target a non-existent addon directory.
    #
    # By importing each module here first (as "1000000001.X"), the alias loop
    # below sets sys.modules["anki_short_story.X"] = sys.modules["1000000001.X"]
    # (same object, __name__ stays numeric).  Subsequent test imports hit the
    # sys.modules cache and never go through the regular importer.
    # Include every module that tests patch or import directly.  If a module is
    # not in this list it will be imported fresh under "anki_short_story.*" and
    # the alias will not be set, causing patch() to target a different object
    # than the one the addon code actually calls.
    for _suffix in ("", ".settings", ".story_dialog", ".story_dialog_commands", ".errors", ".llm", ".story_service"):
        try:
            importlib.import_module(f"{ADDON_NUMERIC_ID}{_suffix}")
        except Exception:
            pass

    # Alias modules: sys.modules["anki_short_story.*"] → sys.modules["1000000001.*"]
    # Anki loaded the addon under the numeric dir name; tests import it by package
    # name. Aliasing gives tests the friendly import while keeping __name__ as the
    # numeric path (so addonFromModule returns "1000000001" and config keys match).
    for key in list(sys.modules.keys()):
        if key == ADDON_NUMERIC_ID or key.startswith(ADDON_NUMERIC_ID + "."):
            alias = "anki_short_story" + key[len(ADDON_NUMERIC_ID):]
            if alias not in sys.modules:
                sys.modules[alias] = sys.modules[key]

    yield aqt.mw

    # Teardown
    try:
        aqt.mw.cleanupAndExit()
        QApplication.processEvents()
    except Exception:
        pass


@pytest.fixture(scope="session")
def anki_mw(anki_app):
    """The real AnkiQt main window."""
    return anki_app


@pytest.fixture(scope="session")
def collection_with_cards(anki_mw):
    """Create a TestLang note type + 3 test cards + field mappings in config."""
    col = anki_mw.col

    # Create note type (idempotent)
    model = col.models.by_name("TestLang")
    if model is None:
        model = col.models.new("TestLang")
        for fname in ("Word", "Definition", "Sentence"):
            col.models.add_field(model, col.models.new_field(fname))
        tmpl = col.models.new_template("Card 1")
        tmpl["qfmt"] = "{{Word}}"
        tmpl["afmt"] = "{{Definition}}"
        col.models.add_template(model, tmpl)
        col.models.add(model)
        model = col.models.by_name("TestLang")

    deck_id = col.decks.get_current_id()
    card_ids = []
    for i in range(3):
        note = col.new_note(model)
        note.fields[0] = f"Wort{i}"
        note.fields[1] = f"Definition{i}"
        note.fields[2] = f"Satz{i}"
        col.add_note(note, deck_id)
        card_ids.extend(c.id for c in note.cards())

    # Write field mappings into config under the numeric addon ID
    model_id = str(model["id"])
    config = _default_config()
    config["mappings"][model_id] = {
        "target_word": "Word",
        "definition": "Definition",
        "target_sentence": "Sentence",
    }
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, config)

    # Insert fake revlog entries so cards show up in most_fails query.
    # most_fails looks for ease=1 reviews with r.id > today_start_ms in the revlog
    # table. Freshly created cards have no review history, so we seed one "Again"
    # review per card with a timestamp in the current review period.
    base_ts = int(time.time() * 1000)  # current time in ms (within today's period)
    col.db.executemany(
        "INSERT INTO revlog (id, cid, usn, ease, ivl, lastIvl, factor, time, type)"
        " VALUES (?, ?, -1, 1, -60, -60, 2500, 60000, 0)",
        [[base_ts + i, cid] for i, cid in enumerate(card_ids)],
    )

    yield {"card_ids": card_ids, "deck_id": deck_id, "model_id": model_id}


@pytest.fixture(scope="session")
def local_llm_server():
    """Start one LocalLLMServer for the entire test session."""
    from e2e.local_llm_server import LocalLLMServer

    server = LocalLLMServer()
    server.start()
    yield server
    server.stop()


@pytest.fixture
def local_llm_config(anki_mw, local_llm_server, collection_with_cards):
    """Configure the add-on to use the local test server for one test.

    Writes 'local' provider settings before the test and restores 'openai'
    settings afterward.  Yields the LocalLLMServer so tests can call
    set_response() / set_error().
    """
    cfg = anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or {}
    cfg["llm"].update(
        {
            "provider": "local",
            "base_url": local_llm_server.base_url,
            "api_key": "local-test",
            "model": "local",
        }
    )
    cfg["annotated_mode"] = False
    cfg["target_language"] = ""
    cfg["translation_language"] = ""
    cfg["tooltip_trigger"] = "click"
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, cfg)
    local_llm_server.reset()

    yield local_llm_server

    cfg["llm"].update(
        {
            "provider": "openai",
            "api_key": "e2e-test-key",
            "model": "gpt-4o-mini",
        }
    )
    cfg["llm"].pop("base_url", None)
    cfg["annotated_mode"] = False
    cfg["target_language"] = ""
    cfg["translation_language"] = ""
    cfg["tooltip_trigger"] = "click"
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, cfg)
