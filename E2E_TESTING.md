# E2E Testing

The e2e suite exercises the complete add-on stack with a real Anki runtime:

- real `aqt.mw`
- real `anki.Collection`
- real Qt widgets
- real `AnkiWebView`
- real add-on hook registration

The suite now covers not only the basic story and settings dialogs, but also annotated mode, prompt-variable flows, LLM scenario wiring, card-link interactions, and lower-level webview click helpers.

---

## Core mechanism: `aqt._run(exec=False)`

Anki 25.09 exposes a testing entry point:

```python
aqt._run(exec=False, argv=["anki"])
```

This initializes the runtime without entering `QApplication.exec()`:

- creates the `AnkiQt` main window and sets `aqt.mw`
- opens a real SQLite collection (`mw.col`)
- loads add-ons from `ANKI_BASE/addons21/`
- fires `gui_hooks.main_window_did_init`

Combined with `pytest-qt`, the suite can interact with real widgets and live webviews in a single process.

---

## How the session is set up

### 1. Isolated `ANKI_BASE`

`e2e/conftest.py` creates a temporary `ANKI_BASE` and symlinks the add-on into `addons21/1000000001`, so Anki loads it exactly as it would in production.

### 2. Language dialog bypass

The first-run language picker is patched away by overriding `ProfileManager.setDefaultLang`.

### 3. Wait for `mw.col`

After `_run(exec=False)`, the suite pumps Qt events until the collection is fully ready.

### 4. Module aliasing

Anki imports the add-on as `1000000001.*`, while tests import `anki_short_story.*`. The conftest aliases both names to the same module objects so `addonFromModule(__name__)` still resolves to the numeric add-on ID.

### 5. Real-ish review history

Fixtures seed the test collection and insert review-log rows so strategy-based card selection behaves like real usage.

### 6. Python-level HTML capture where needed

`AnkiWebView.setHtml(...)` ultimately goes through Anki's local HTTP layer, so tests sometimes patch `setHtml` directly instead of relying on immediate DOM readback.

---

## Fixture chain

```text
qapp
  -> anki_base
    -> anki_app
      -> anki_mw
      -> collection fixtures
```

All fixtures are `scope="session"`: Anki starts once, the add-on loads once, and the suite shares one initialized runtime.

---

## How to run

Recommended:

```bash
python3 scripts/dev.py test-e2e
```

Directly with Anki's Python also works:

```bash
"$(python3 scripts/dev.py info 2>&1 | grep 'Anki Python:' | sed 's/Anki Python: *//')" -m pytest --pyargs e2e -vv
```

Outside Anki's Python, the suite skips automatically.

---

## What has to be covered

The goal is to cover all modes (hobo, standard and annotated mode), apply various settings and click around. The annotated mode especially needs to be thoughoughly tested.

---

## Known limitations

| Item | Detail |
|------|--------|
| Real Qt/WebEngine teardown is fragile | the session-force-exit hook avoids hangs after pytest finishes |
| macOS/Qt can emit `FileOpen` events | the conftest swallows them so Anki does not try to "open" the test path |
| `toHtml()` is asynchronous | some tests capture HTML at the Python boundary instead |

---

## Pitfalls we've already hit

### 1. Polling helpers must wait for a condition, not merely "any result"

If a helper returns the first non-`None` value, it may stop on `False` before the UI has mounted. Prefer the condition-oriented helpers in `e2e/helpers.py`.

### 2. Qt WebEngine teardown can deadlock after `exec=False`

The `pytest_sessionfinish` hook force-exits after the summary to bypass known teardown hangs.

### 3. Child processes can keep stdout pipes open

The same hook also kills child processes such as media playback helpers before exiting.

### 4. Svelte only updates some DOM paths for jobs it initiated itself

If you need the frontend to react exactly as a user would see it, prefer clicking the real UI instead of dispatching a backend command directly.

### 5. Strategy-sensitive tests need seeded review history

If a test expects `most_fails` or related strategies to surface certain cards, seed the appropriate revlog rows in the fixture first.
