# E2E Testing

The e2e suite exercises the **complete add-on stack** — real `aqt.mw`, real
`anki.Collection` on SQLite, real Qt widgets, real `AnkiWebView`, and real
add-on hook registration — inside a single pytest session.

---

## Core mechanism: `aqt._run(exec=False)`

Anki 25.09 exposes a testing entry point:

```python
aqt._run(exec=False, argv=["anki"])
```

This initialises the entire Anki runtime without entering `QApplication.exec()`:

- Creates the `AnkiQt` main window and sets `aqt.mw`
- Opens a real SQLite collection (`mw.col`)
- Loads add-ons from `ANKI_BASE/addons21/`
- Fires `gui_hooks.main_window_did_init` (registers menus, migrates config, etc.)

Combined with `pytest-qt`'s `qtbot`, the suite can interact with real Qt
widgets (`QTest.mouseClick`, `waitUntil`) and inspect live HTML served by
`AnkiWebView`.

---

## Directory layout

```
e2e/
  __init__.py
  conftest.py                  — session setup: Anki init + shared fixtures
  test_story_dialog.py         — StoryWebDialog tests (7 tests)
  test_settings_dialog.py      — SettingsDialog lifecycle tests (4 tests)
  test_settings_navigation.py  — Settings tab navigation + Test API tests (2 tests)
```

---

## How the session is set up (`conftest.py`)

### 1. Isolated Anki base directory

```
tmp/anki_base0/
  addons21/
    1000000001 → /path/to/repo/addon/anki_short_story   (symlink)
```

`ANKI_BASE` env var points to this temp dir.  Each test session gets a fresh
directory, so it never touches the user's real Anki data.

The add-on is symlinked under its numeric ID so Anki loads it exactly as it
would in production via `__import__("1000000001")`.

### 2. Language dialog bypass

On first run Anki shows a language-selection dialog.  The conftest patches
`ProfileManager.setDefaultLang` to write `"en_US"` directly into the profile
metadata, suppressing the dialog:

```python
def _skip_lang_dialog(self, idx):
    self.meta["defaultLang"] = "en_US"

with patch.object(ProfileManager, "setDefaultLang", _skip_lang_dialog):
    aqt._run(exec=False, argv=["anki"])
```

### 3. Wait for `mw.col`

`_run(exec=False)` returns before all deferred Qt timers have fired.  The
conftest polls until `aqt.mw.col is not None` (≤ 4 s), then hides the main
window so the user cannot accidentally close it:

```python
for _ in range(200):          # 200 × 20 ms = 4 s
    QApplication.processEvents()
    time.sleep(0.02)
    if aqt.mw and aqt.mw.col is not None:
        break
aqt.mw.hide()
```

### 4. Module aliasing — the key trick

Anki loads the add-on as `1000000001` (the numeric dir name).  All module
`__name__` attributes are therefore `"1000000001.story_dialog"`,
`"1000000001.settings.commands"`, etc.  This matters because `addonFromModule`
uses `__name__.split(".")[0]` to derive the config key:

```python
addon = mw.addonManager.addonFromModule(__name__)   # must return "1000000001"
mw.addonManager.writeConfig(addon, config)
```

Test code, however, imports via the friendly package name:

```python
from anki_short_story.story_dialog import StoryWebDialog
```

If Python imports `anki_short_story.story_dialog` *fresh* (not from cache),
it gives the module `__name__ = "anki_short_story.story_dialog"`, and
`addonFromModule` returns `"anki_short_story"` — a nonexistent addon dir that
causes `FileNotFoundError` on any config read/write.

**Fix — two steps:**

1. **Eager import** every module tests will use via the *numeric* path so they
   are cached in `sys.modules["1000000001.*"]` with correct `__name__`:

```python
for suffix in ("", ".settings", ".story_dialog", ".errors", ".llm", ".story_service"):
    importlib.import_module(f"1000000001{suffix}")
```

2. **Alias loop** maps the friendly name to the same module object:

```python
for key in sys.modules:
    if key == "1000000001" or key.startswith("1000000001."):
        alias = "anki_short_story" + key[len("1000000001"):]
        if alias not in sys.modules:
            sys.modules[alias] = sys.modules[key]
```

After this, `from anki_short_story.story_dialog import StoryWebDialog` hits
the `sys.modules` cache and returns the object whose `__name__` is still
`"1000000001.story_dialog"`.  Config keys are always correct.

### 5. Fake revlog entries

The `most_fails` card strategy queries the `revlog` table for cards where the
user pressed "Again" (`ease=1`) within the current review period.  Freshly
created test cards have no review history, so the query returns nothing and
`open_if_cards` returns `False`.

The `collection_with_cards` fixture seeds one "Again" review per card directly
into SQLite:

```python
base_ts = int(time.time() * 1000)   # timestamp within today's period
col.db.executemany(
    "INSERT INTO revlog (id, cid, usn, ease, ivl, lastIvl, factor, time, type)"
    " VALUES (?, ?, -1, 1, -60, -60, 2500, 60000, 0)",
    [[base_ts + i, cid] for i, cid in enumerate(card_ids)],
)
```

### 6. `AnkiWebView.setHtml` interception

`AnkiWebView.setHtml` does **not** use Qt's native method — it stores the HTML
in Anki's local HTTP server and navigates to a URL.  Calling
`page().toHtml(callback)` therefore returns an empty skeleton until the HTTP
page load completes.

The HTML test captures content at the Python level with `patch.object`:

```python
with patch.object(AnkiWebView, "setHtml", capturing_setHtml):
    StoryWebDialog.open_if_cards(...)
assert "Generate" in html_log[-1]
```

Settings tests use `_render_settings_html(config)` directly rather than
reading back the DOM.

---

## Fixture chain

```
qapp (pytest-qt)
  └── anki_base (session) — temp ANKI_BASE dir + symlink
        └── anki_app (session) — aqt._run, eager imports, alias loop
              ├── anki_mw (session) — aqt.mw (convenience alias)
              └── collection_with_cards (session) — TestLang model + 3 notes
                                                     + config mappings
                                                     + fake revlog entries
```

All fixtures are `scope="session"`: Anki starts once, the add-on loads once,
and all 13 tests share the same `mw` and collection.

---

## How to run

E2E tests require Anki's uv (which bundles `aqt`, `anki`, and `PyQt6`).
They **skip automatically** when run outside Anki's uv.

```bash
# Anki's uv is at a fixed path on macOS
ANKI_UV="/Applications/Anki.app/Contents/MacOS/uv"

# E2E tests only
$ANKI_UV run pytest e2e/ -v

# Full suite: unit + architecture + e2e
$ANKI_UV run pytest

# Outside Anki's uv — e2e skips cleanly, unit tests run normally
uv run pytest          # SKIPPED: No module named 'aqt'
```

**Direct Python invocation** (useful for debugging individual tests):

```bash
ANKI_PYTHON="/Users/$USER/Library/Application Support/AnkiProgramFiles/.venv/bin/python3"
"$ANKI_PYTHON" -m pytest e2e/ -v
"$ANKI_PYTHON" -m pytest e2e/test_story_dialog.py::TestStoryDialogBridgeCommands -v
```

---

## What's covered

| Test | Layer exercised |
|------|----------------|
| `test_open_if_cards_returns_false_for_empty_deck` | `open_if_cards` gate, SQL query |
| `test_open_if_cards_returns_true_with_mapped_cards` | full card-fetch → dialog lifecycle |
| `test_dialog_is_non_modal` | `QDialog.isModal()` on real widget |
| `test_dialog_html_contains_expected_ui_elements` | Jinja2 template → `AnkiWebView.setHtml` |
| `test_close_button_hides_dialog` | `QTest.mouseClick` on real `QPushButton` |
| `test_generate_story_command_calls_llm` | pycmd bridge → background thread → LLM (mocked) |
| `test_refresh_cards_command_does_not_crash` | `refresh_cards` pycmd with real `mw` |
| `test_settings_dialog_creates_and_shows` | `SettingsDialog` visible as real `QDialog` |
| `test_initial_state_injected_into_webview` | `_render_settings_html` produces `__INITIAL_STATE__` |
| `test_initial_state_has_required_keys` | `build_initial_state` JSON has required keys |
| `test_save_command_writes_config` | `settings_save` pycmd calls `addonManager.writeConfig` |
| `test_all_tabs_are_reachable` | all 6 Svelte tabs clickable in real `AnkiWebView` DOM |
| `test_test_api_fires_backend` | `async_cmd test_api` bridge → background thread → `story_service` (mocked) |

---

## Known limitations

| Item | Detail |
|------|--------|
| macOS only | `aqt._run` path is macOS-specific in this project; CI runs unit tests only |
| Anki window briefly visible | `_run(exec=False)` creates a real window; conftest hides it with `mw.hide()` after `mw.col` is ready |
| `WebEnginePage not deleted` warnings | Benign Qt teardown messages when `AnkiWebView` instances outlive the session profile cleanup; do not indicate failures |
| `toHtml()` is async | DOM readback via `page().toHtml()` requires a full HTTP page load; tests use `setHtml` interception or Python-level checks instead |
