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

**Via dev.py** (recommended):

```bash
python3 scripts/dev.py test-e2e    # all e2e tests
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
| `WebEnginePage not deleted` warnings | Qt teardown message when dialogs outlive profile cleanup. See "Pitfall #2" below — without our `pytest_sessionfinish` force-exit hook this deadlocks the whole process |
| `toHtml()` is async | DOM readback via `page().toHtml()` requires a full HTTP page load; tests use `setHtml` interception or Python-level checks instead |

---

## Pitfalls we've already hit (read before touching the suite)

### Pitfall #1 — Polling helpers must wait for a *condition*, not "any result"

**Symptom:** Tests fail instantly (~0.1s) with `TimeoutError: Svelte … did not mount in time` or `Expected 7 tabs, got 0`, even though the app DOES mount a moment later.

**Root cause:** A polling helper that waits for the JS expression to return a non-`None` value will return the first `False` / `0` / `""` it sees — not what the caller wanted. Example of the regression: `wait_for_js(dialog, "document.querySelector('[data-generate-story]') !== null")` returned `False` immediately (before Svelte mounted), the caller did `if not result: raise TimeoutError`, and the test "failed" in 80ms without actually waiting.

**Rule of thumb:** Anything that tests for DOM presence, tab count, or any "waiting-for" condition must use `wait_for_js_condition(dialog, expr, predicate=..., timeout=…)` (in `e2e/helpers.py`), which loops until the predicate is satisfied. The default predicate (`bool`) handles truthy waits; pass a lambda for specific values (`lambda n: n >= 7`, `lambda n: n == 0`, `lambda s: s == "Annotated mode"`, etc.).

Use `wait_for_js` (first non-None) only when you genuinely want "grab whatever JS returns right now, including empty string / zero".

### Pitfall #2 — Qt WebEngine teardown deadlock

**Symptom:** `pytest` finishes, prints the pass/fail summary, then the process **hangs forever**. Stderr keeps emitting `Release of profile requested but WebEnginePage still not deleted. Expect troubles !`. `scripts/dev.py`'s 5-minute idle timeout eventually terminates it.

**Root cause:** With `exec=False` there is no running Qt event loop. When pytest teardown runs `aqt.mw.cleanupAndExit()` or the Python interpreter GCs the QApplication, Qt tries to release the shared `QWebEngineProfile`. The profile's destructor waits for every `QWebEnginePage` to be deleted — but those pages are queued for `deleteLater()` which needs an event loop to drain. Deadlock.

**Fix in place:** `e2e/conftest.py` defines a `pytest_sessionfinish` hook with `hookwrapper=True, tryfirst=True` that, AFTER all other session-finish hooks (including TerminalReporter's summary print) return, calls `os._exit(exitstatus)` directly. This bypasses Qt teardown entirely. Do NOT remove that hook.

**Why `tryfirst=True` matters:** Wrapper hooks run nested — the outermost wrapper's post-yield code runs last. `tryfirst=True` makes our wrapper OUTERMOST, so our `os._exit` runs AFTER `TerminalReporter.pytest_sessionfinish` (which is itself a wrapper whose post-yield calls `summary_stats()`).

### Pitfall #3 — Subprocess-inherited fds keep dev.py's pipe open

**Symptom:** Pytest exits cleanly (via the hook above), summary is printed, but `scripts/dev.py` **still hangs** until its idle timeout fires.

**Root cause:** Anki spawns helper subprocesses (`mpv` audio servers, `waitress` HTTP server, etc.). They inherit pytest's stdout/stderr fds. Even after `os._exit()` kills the pytest process, those subprocesses still hold write-ends of the pipe to `dev.py`. `dev.py`'s reader thread (`for line in iter(process.stdout.readline, "")`) never sees EOF because the pipe still has writers.

**Fix in place:** The `pytest_sessionfinish` hook runs `pgrep -P $PID` + `kill -9` against every direct child of the pytest process before `os._exit`. If you add new long-lived subprocess usage, make sure they're either killed explicitly or run with their stdio redirected away from the inherited fds.

### Pitfall #4 — Bypassing the UI click loses Svelte's `startAsyncOp` tracking

**Symptom:** Test directly dispatches `async_cmd:generate_story` via `dialog.dispatch_bridge_command(...)`, backend runs fine and emits `onAsyncDone(...)`, but the Svelte DOM never updates (no `[data-card-id]`, no story tokens rendered).

**Root cause:** `story_ui/src/lib/async-jobs.ts::handleAsyncDone` looks up the job by ID in a client-side map that is ONLY populated by `startAsyncOp` (called from the Svelte button onclick handler). A command dispatched straight from Python carries a UUID that Svelte has never seen, so the matching job is missing and the store is never updated.

**Rule of thumb:** If the test needs to verify DOM state after a backend result, it must click the real button via `_click_generate_in_webview` (or equivalent) so that Svelte's own `startAsyncOp` registers the job. Direct `dispatch_bridge_command` is fine for tests that only check `onAsyncDone` bytes in the eval-capture list.

### Pitfall #5 — Backend card linking only sees the cards in the request

**Symptom:** `linked_tokens=0` in the backend log, `[data-card-id]` never appears in the DOM, even though the deck contains a card whose word matches the token lemma.

**Root cause:** `card_linker.resolve_card_links(story_data, visible_cards)` scans ONLY the cards whose IDs were passed in the `generate_story` request (via `card_ids` → `get_card_data_by_ids`). It does NOT search the entire deck.

**Rule of thumb:** When writing a test that exercises lemma recovery, make sure the cards you expect recovery to find are in the card_ids actually sent to the backend. For button-click flows, that means seeding the revlog so the `most_fails` strategy surfaces the right cards (see `collection_with_linkable_cards` in `e2e/conftest.py`).
