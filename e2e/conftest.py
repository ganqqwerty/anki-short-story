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
from copy import deepcopy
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
            "prompt_template": "Write a concise story with a clear conflict.",
            "prompt_card_fields": ["word", "sentence"],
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
        "target_language": "German",
        "translation_language": "English",
        "tooltip_trigger": "click",
        "tweaks": [{"label": "Shorter", "prompt": "Make it shorter"}],
        "debug_logging": False,
    }


def _process_events_until(predicate, timeout_s: float, message: str) -> None:
    """Pump the Qt event loop until *predicate* becomes truthy."""
    from PyQt6.QtWidgets import QApplication

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        QApplication.processEvents()
        if predicate():
            return
        time.sleep(0.02)
    pytest.fail(message)


def _start_anki_runtime() -> None:
    """Start Anki with sanitized argv for the E2E session."""
    import aqt
    from aqt.profiles import ProfileManager

    def _skip_lang_dialog(self, idx: int) -> None:
        """Bypass the language-selection dialog on first run."""
        self.meta["defaultLang"] = "en_US"

    startup_argv = ["anki"]
    with (
        patch.object(ProfileManager, "setDefaultLang", _skip_lang_dialog),
        patch.object(sys, "argv", startup_argv.copy()),
    ):
        try:
            aqt._run(exec=False, argv=startup_argv)
        except Exception as exc:
            raise RuntimeError(
                "E2E startup could not create a fresh Anki runtime. "
                "Close any standalone Anki app and rerun `python3 scripts/dev.py test-e2e`."
            ) from exc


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
def qapp(anki_base):
    """Provide pytest-qt with the real AnkiApp instead of a plain QApplication."""
    import aqt
    from PyQt6.QtCore import QEvent
    from PyQt6.QtWidgets import QApplication

    original_event = aqt.AnkiApp.event

    def _event_without_file_open(self, evt):
        if evt is not None and evt.type() == QEvent.Type.FileOpen:
            # macOS/Qt can translate a pytest suite path into a FileOpen event.
            # E2E runs never want Anki to import/open external files, so swallow
            # the event instead of surfacing a misleading "Unsupported file type."
            return True
        return original_event(self, evt)

    with patch.object(aqt.AnkiApp, "event", _event_without_file_open):
        app = QApplication.instance()
        if app is not None and not isinstance(app, aqt.AnkiApp):
            raise RuntimeError(
                "E2E tests require a fresh real aqt.AnkiApp. "
                f"An existing {type(app).__name__} is already attached to this process."
            )
        if app is None:
            _start_anki_runtime()
            app = QApplication.instance()

        if app is None or not isinstance(app, aqt.AnkiApp):
            raise RuntimeError(
                "E2E tests require a real aqt.AnkiApp; "
                f"got {type(app).__name__ if app is not None else 'None'} instead. "
                "A standalone Anki app may already be running; close it and rerun the E2E suite."
            )

        yield app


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
    from PyQt6.QtWidgets import QApplication

    _process_events_until(
        lambda: aqt.mw is not None and aqt.mw.col is not None,
        timeout_s=4.0,
        message="Anki did not finish initializing within 4s (mw.col is None)",
    )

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

    # Teardown — best effort. Qt WebEngine profile release deadlocks if any
    # QWebEnginePage is still alive, so ``pytest_sessionfinish`` below force-
    # exits the process after pytest has reported. We keep this attempt for
    # completeness in case Qt ever learns to clean up reliably.
    try:
        aqt.mw.cleanupAndExit()
        QApplication.processEvents()
    except Exception:
        pass


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_sessionfinish(session, exitstatus):
    """Force-exit after summary print to skip Qt WebEngine teardown hang.

    After the last test and all fixture teardowns, Qt's
    ``QWebEngineProfile`` destructor deadlocks waiting for still-alive
    ``QWebEnginePage`` objects that can't be garbage-collected without a
    running event loop (``exec=False``). The result is ``Release of profile
    requested but WebEnginePage still not deleted. Expect troubles!``
    repeated forever.

    ``hookwrapper=True`` + ``tryfirst=True`` makes this the OUTERMOST
    wrapper: its pre-yield runs first, its post-yield runs LAST — after
    every other ``pytest_sessionfinish`` has returned, including
    TerminalReporter's wrapper whose post-yield prints the pass/fail
    summary via ``summary_stats()``. After our yield:
      1. Flush stdout/stderr so the summary bytes reach dev.py's pipe.
      2. SIGKILL any subprocesses Anki spawned (``mpv``, ``waitress``, …)
         so their inherited stdout fds release — otherwise dev.py's pipe
         reader never sees EOF and dev.py hangs even after our ``os._exit``.
      3. ``os._exit`` bypasses Qt teardown and pytest's own
         ``pytest_unconfigure``.
    """
    yield  # let TerminalReporter.pytest_sessionfinish print the summary

    import os
    import signal
    import subprocess
    import sys

    sys.stdout.flush()
    sys.stderr.flush()

    try:
        result = subprocess.run(
            ["pgrep", "-P", str(os.getpid())],
            capture_output=True,
            text=True,
            timeout=2,
        )
        for pid_str in result.stdout.split():
            try:
                os.kill(int(pid_str), signal.SIGKILL)
            except (ValueError, OSError):
                pass
    except Exception:
        pass

    os._exit(int(exitstatus))


@pytest.fixture(scope="session")
def anki_mw(anki_app):
    """The real AnkiQt main window."""
    return anki_app


@pytest.fixture(autouse=True)
def restore_addon_config(anki_mw):
    """Restore the full add-on config after each E2E test."""
    original = deepcopy(anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or _default_config())
    yield
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, deepcopy(original))


@pytest.fixture
def collection_with_cards(anki_mw):
    """Create an isolated test deck + 3 test cards + field mappings in config."""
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

    deck_id = col.decks.id(f"TestLangE2E::{time.time_ns()}", create=True)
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


@pytest.fixture
def collection_with_linkable_cards(anki_mw, collection_with_cards):
    """Extend ``collection_with_cards`` with cards whose Word field matches
    fixture lemmas used by card-linking tests (``gehen``, ``Bank`` x2 for
    ambiguity tie-breaking). Leaves addon config untouched — relies on the
    mapping already written by ``collection_with_cards``.
    """
    col = anki_mw.col
    model = col.models.by_name("TestLang")
    deck_id = collection_with_cards["deck_id"]

    linkable_card_ids: list[int] = []
    test_cards = [
        ("gehen", "to go", "Ich gehe nach Hause."),
        ("Bank", "bank (financial)", "Die Bank ist geschlossen."),
        ("Bank", "bench", "Die Bank im Park ist alt."),
        ("aufstehen", "to get up", "Er steht jeden Tag auf."),
    ]
    for word, defn, sentence in test_cards:
        note = col.new_note(model)
        note.fields[0] = word
        note.fields[1] = defn
        note.fields[2] = sentence
        col.add_note(note, deck_id)
        linkable_card_ids.extend(c.id for c in note.cards())

    # Seed revlog entries with MORE "Again" reviews than the Wort cards so that
    # the ``most_fails`` card selection strategy surfaces the linkable cards
    # when the story dialog computes its initial state. Without this, the UI
    # would pick the original 3 Wort cards and the LLM fixture's lemmas
    # (aufstehen, gehen, Bank) would not have matching visible_cards.
    base_ts = int(time.time() * 1000) + 1_000_000  # well after collection_with_cards's seeds
    rows = []
    for i, cid in enumerate(linkable_card_ids):
        # 5 "Again" reviews each — more than the 1 seeded per Wort card above.
        for rev in range(5):
            rows.append([base_ts + i * 10 + rev, cid])
    col.db.executemany(
        "INSERT INTO revlog (id, cid, usn, ease, ivl, lastIvl, factor, time, type)"
        " VALUES (?, ?, -1, 1, -60, -60, 2500, 60000, 0)",
        rows,
    )

    yield {
        "card_ids": linkable_card_ids,
        "deck_id": deck_id,
        "model_id": collection_with_cards["model_id"],
    }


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

    Writes 'local' provider settings before the test. The autouse config
    snapshot fixture restores the original config afterward.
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
    cfg["target_language"] = "German"
    cfg["translation_language"] = "English"
    cfg["tooltip_trigger"] = "click"
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, cfg)
    local_llm_server.reset()

    yield local_llm_server
