# Anki API Reference for anki-short-story

Practical patterns and gotchas for accessing Anki's Python API from this add-on.
All examples come from actual code in this repository.

> **Before using any Anki API**: Read the installed source at
> `~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages`.
> Hook names, class attributes, and function signatures change between versions.

### Key files to read before writing add-on code

| File | What it contains |
|------|-----------------|
| `aqt/gui_hooks.py` | All GUI hooks and their signatures (e.g. `profile_did_open`) |
| `aqt/main.py` | The `AnkiQt` class (`mw`) — what attributes and methods it actually has |
| `aqt/utils.py` | Helper functions (`showInfo`, `showQuestion`, etc.) |
| `anki/hooks.py` + `anki/hooks_gen.py` | Legacy and generated backend hooks |
| `aqt/editor.py` | Editor hooks and the `Editor` class |
| `aqt/reviewer.py` | Reviewer hooks |
| `anki/collection.py` | The collection object (`mw.col`) API |
| `anki/notes.py` | Note object and operations |
| `anki/decks.py` | Deck operations |

---

## A. Entry Points & Bootstrap

`mw` is the singleton main window, imported from `aqt`:

```python
from aqt import mw
```

All add-on logic starts from hooks registered in `__init__.py`. Anki loads
`__init__.py` at startup — do not put expensive work at module level.

**Safe startup hook**: `gui_hooks.main_window_did_init` fires after Anki is
fully loaded (UI ready, profile selected). This is the right place for
initialization that needs `mw.col`.

```python
from aqt import gui_hooks

gui_hooks.main_window_did_init.append(_migrate_config)
gui_hooks.main_window_did_init.append(_setup_menu)
```

**Guard `mw.col`**: the collection can be `None` if no profile is loaded:

```python
def _populate_deck_menu(menu):
    if not mw.col:
        return
    for deck_id, deck_name in get_all_decks(mw.col):
        ...
```

---

## B. Hook Registration

Hooks used in this add-on (from `__init__.py`, `reviewer_menu.py`,
`deck_browser_menu.py`, `congrats_page.py`):

| Hook | Signature | Used for |
|------|-----------|----------|
| `gui_hooks.main_window_did_init` | `()` | Startup tasks (config migrate, menu setup) |
| `gui_hooks.overview_did_refresh` | `(overview)` | Detect end of review session |
| `gui_hooks.overview_will_render_bottom` | `(link_handler, links)` | Add bottom bar buttons |
| `gui_hooks.reviewer_will_show_context_menu` | `(reviewer, menu)` | Add items to reviewer More menu |
| `gui_hooks.deck_browser_will_show_options_menu` | `(menu, deck_id)` | Add items to deck context menu |

Register and unregister with `.append()` / `.remove()`:

```python
gui_hooks.overview_did_refresh.append(on_overview_did_refresh)
# To remove later:
gui_hooks.overview_did_refresh.remove(on_overview_did_refresh)
```

---

## C. Configuration API

Accessed via `mw.addonManager`. The `addon` identifier is the numeric add-on
folder name (e.g. `1000000001`).

```python
# Resolve addon id from any module in the package
addon = mw.addonManager.addonFromModule(__name__)

# Read current config (returns dict or None)
config = mw.addonManager.getConfig(addon) or {}

# Write updated config back
mw.addonManager.writeConfig(addon, updated_config)

# Read the shipped defaults (from config.json)
defaults = mw.addonManager.addonConfigDefaults(addon) or {}

# Register the "Config" button in Add-ons manager
mw.addonManager.setConfigAction(__name__, callback)

# Add-on files directory (for log files, temp files, etc.)
addon_dir = mw.addonManager.addonsFolder(addon)
```

**Deep-merge pattern** (picks up new nested keys from defaults without
clobbering user values) — see `config_migration.py` for the full
implementation. Always call at startup, before reading config.

---

## D. Collection API

All direct `col.*` calls are isolated in `db_helpers.py` (PURE layer). UI and
SETTINGS layers call these wrappers instead of touching `col` directly.

```python
# Note types
col.models.all_names_and_ids()    # → list of NamedID objects (.id, .name)
col.models.get(model_id)          # → dict with 'flds', 'css', etc. — or None

# Decks
col.decks.all_names_and_ids()     # → list of NamedID objects
col.decks.get_current_id()        # → int (current deck id)
col.decks.name(deck_id)           # → str

# Raw SQL (SELECT only — avoid writes here)
col.db.all(sql, *params)          # → list of tuples
col.db.scalar(sql, *params)       # → single value
col.db.list(sql, *params)         # → list of values from first column

# Object access
col.get_card(card_id)             # → Card object
col.get_note(note_id)             # → Note object
col.card_stats_data(card_id)      # → FSRS metrics object

# Deck config (for FSRS detection)
col.decks.get_deck_configs_for_update(deck_id)  # → DeckConfigsForUpdate

# Scheduler
col.sched._is_finished()          # PRIVATE API — see warning below
```

**Warning: private API**: `col.sched._is_finished()` is prefixed with
underscore and could break in any Anki update. It is only used in one place,
isolated in `db_helpers.is_review_session_finished()`. Do not call it directly
anywhere else.

---

## E. Card and Note Data Access

Fields are indexed by ordinal, not name. You must map field name → ordinal
before reading:

```python
model = col.models.get(note.mid)
field_ord = {fld["name"]: fld["ord"] for fld in model["flds"]}

# Then read by ordinal:
word = note.fields[field_ord["Front"]]
```

Useful shortcuts:

```python
card.note()     # → Note object for the card
note.mid        # → note type ID (int)
note.fields     # → list of field values in ordinal order
note.tags       # → list of tag strings
card.id         # → card ID
card.nid        # → note ID
card.did        # → deck ID
```

The `get_cards_for_story_with_strategy()` function in `story_service.py` shows
the full pattern: SQL query → card IDs → `col.get_card()` → `card.note()` →
field extraction.

---

## F. UI: Dialogs

From `story_dialog.py` and `settings/__init__.py`:

```python
from aqt.qt import QDialog, QVBoxLayout, qconnect
from aqt.webview import AnkiWebView

class MyDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setModal(False)        # non-modal: user can switch to Anki
        self.setMinimumSize(900, 700)

        layout = QVBoxLayout(self)
        self.webview = AnkiWebView(parent=self)
        self.webview.requiresCol = False   # allow opening without a collection
        self.webview.set_bridge_command(self._on_bridge_cmd, self)
        layout.addWidget(self.webview)

        self.webview.setHtml(html_string)  # scripts execute normally here

    def _on_bridge_cmd(self, cmd: str):
        ...  # handle pycmd() calls from JS

# Show maximized and bring to front:
dialog.showMaximized()
dialog.raise_()
dialog.activateWindow()
```

**Singleton pattern**: `StoryWebDialog` uses a class variable `_instance` to
ensure only one dialog is open at a time. Before opening, close any existing
instance.

---

## G. JavaScript Bridge

**JS → Python** (`pycmd()` in JavaScript):
```javascript
// Simple command:
pycmd("open_settings");

// Command with JSON payload:
pycmd("generate_story:" + JSON.stringify(cardIds));
```

**Python → JS** (via `eval_fn`):
```python
# eval_fn is webview.eval, passed into handlers
eval_fn(f"document.getElementById('status').innerText = {json.dumps(message)};")
```

**Critical safety rules** (from `story_dialog_commands.py`):

1. **Always `json.dumps()` user-controlled data** — never raw f-string interpolation:
   ```python
   # WRONG — XSS risk if story contains quotes or </script>
   eval_fn(f"showResult('{story}')")

   # CORRECT
   eval_fn(f"showResult({json.dumps(story)})")
   ```

2. **`element.innerHTML = html` does NOT execute `<script>` tags** — it is a browser security feature. Inject JavaScript directly via `eval_fn()`:
   ```python
   # WRONG — scripts silently ignored
   eval_fn(f"div.innerHTML = {json.dumps(html_with_scripts)}")

   # CORRECT — inject JS separately
   eval_fn(f"div.innerHTML = {json.dumps(html)}; {javascript_code}")
   ```

3. **Functions must be on `window.*` for `onclick` handlers**:
   ```javascript
   // WRONG — not accessible from onclick="myHandler()"
   (function() {
       function myHandler() { ... }
   })();

   // CORRECT
   window.myHandler = function() { ... };
   ```

4. **Jinja2 `|safe` filter for JSON in templates** (prevents HTML-escaping of quotes):
   ```html
   <!-- WRONG — Jinja2 escapes " to &#34; -->
   <script type="application/json">{{ my_json }}</script>

   <!-- CORRECT — json.dumps() already makes it safe -->
   <script type="application/json">{{ my_json|safe }}</script>
   ```

---

## H. Thread Safety

Long I/O (LLM calls, TTS, file I/O) must not block the main thread. Pattern
from `story_dialog_commands.py`:

```python
import json
import threading
from aqt import mw

def _handle_generate(card_ids, eval_fn, deck_id):
    config = mw.addonManager.getConfig(...) or {}

    def _do_call():
        # Runs in background thread — no UI access here
        result, error = call_external_api(config)

        def _update_ui():
            # Runs on main thread — safe to call eval_fn
            if error:
                eval_fn(f"onError({json.dumps(error)});")
            else:
                eval_fn(f"onSuccess({json.dumps(result)});")

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_call, daemon=True).start()
```

Rules:
- Background thread: all network I/O, file I/O, CPU-heavy work
- Main thread only: `eval_fn()`, `webview.eval()`, any Qt widget manipulation
- Always use `mw.taskman.run_on_main(callback)` to schedule UI updates from a thread
- `daemon=True` ensures threads don't prevent Anki from exiting

---

## I. Keeping Anki Imports Out of Pure Code

PURE layer modules (e.g. `db_helpers.py`, `card_strategies.py`, `story_service.py`)
must not import `aqt` or `anki` at module level — this allows unit tests to run
without Anki installed.

Use `TYPE_CHECKING` guard for type hints:

```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from anki.collection import Collection
    from anki.cards import Card

def get_card_data(col: "Collection", card_id: int) -> dict:
    card = col.get_card(card_id)
    ...
```

- `Collection` (and other Anki types) are only imported during static analysis
- At runtime the string annotation `"Collection"` is never evaluated
- All `col.*` calls are centralized in `db_helpers.py`

Architecture rule: see `tests/test_architecture/test_rule1_no_anki_at_module_level.py`.

---

## J. Dark Theme Detection

From `story_dialog.py`:

```python
def _is_dark_theme() -> bool:
    try:
        from aqt.theme import theme_manager
        if hasattr(theme_manager, 'night_mode'):
            return bool(theme_manager.night_mode)
    except Exception:
        pass

    # Fallback: check palette brightness
    try:
        palette = mw.app.palette()
        bg_color = palette.color(palette.ColorRole.Window)
        return bool(bg_color.lightness() < 128)
    except Exception:
        pass

    return False  # default to light theme
```

Use CSS variables (e.g. `--bg-primary`, `--text-primary`) for all colors so
that light/dark mode is handled in one place. See the CSS block in
`story_dialog.py:_render_story_generator()`.

---

## K. Menu Integration

**Tools menu** (global add-on menu, from `__init__.py`):

```python
from aqt.qt import qconnect

submenu = mw.form.menuTools.addMenu("My Add-on")
action = submenu.addAction("Open Settings")
qconnect(action.triggered, _open_settings)
```

**Reviewer context menu** (from `reviewer_menu.py`):

```python
def setup_reviewer_menu():
    from aqt import gui_hooks
    gui_hooks.reviewer_will_show_context_menu.append(_add_reviewer_action)

def _add_reviewer_action(reviewer, menu):
    action = menu.addAction("Generate Short Story")
    qconnect(action.triggered, lambda: _open_story_dialog(reviewer))
```

**Deck browser options menu** (from `deck_browser_menu.py`):

```python
def setup_deck_browser_menu():
    from aqt import gui_hooks
    gui_hooks.deck_browser_will_show_options_menu.append(_add_deck_action)

def _add_deck_action(menu, deck_id):
    action = menu.addAction("Generate Short Story")
    qconnect(action.triggered, lambda: _open_story_dialog(deck_id))
```

Use `qconnect` (not `.connect`) for Qt signal connections — it handles the
Anki-specific signal compatibility layer.

---

## L. Browser Integration

Open the Anki card browser filtered to a specific card (from
`story_dialog_commands.py`):

```python
from aqt import mw
from aqt.browser import Browser

def open_browser(card_id: int) -> None:
    browser = Browser(mw, search=(f"cid:{card_id}",))
    browser.show()
```

---

## M. Logging

Logging is set up in `__init__.py`. All modules use the standard library
`logging` module with a hierarchical logger name:

```python
import logging
logger = logging.getLogger(__name__)

# Usage:
logger.debug("bridge received: %s", cmd)   # debug: verbose tracing
logger.info("config migrated")             # info: normal lifecycle events
logger.warning("API key missing")          # warning: degraded functionality
logger.error("LLM call failed: %s", err)  # error: failure that affects the user
```

Debug logging is toggled via `config["debug_logging"]` (requires restart).
File logging always runs at DEBUG level; console respects the config toggle.

Log file location: `{profile_folder}/addons21/{addon_id}/anki_short_story.log`
(rotating, max 1 MB, 3 backups).

---

## N. Temp Files and Profile Folder

```python
# Profile folder (user-specific, survives upgrades):
mw.pm.profileFolder()   # e.g. ~/Library/Application Support/Anki2/User 1

# Temp files pattern (clean up on close):
import os
temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
os.makedirs(temp_dir, exist_ok=True)
```

Always clean up temp files: in `closeEvent` of dialogs and on startup
(`gui_hooks.main_window_did_init`). See `tts.cleanup_tts_files()`.

---

## O. Version Compatibility

Parse `aqt.appVersion` for feature detection:

```python
import aqt
anki_version = tuple(int(segment) for segment in aqt.appVersion.split("."))

if anki_version >= (2, 1, 55):
    # use new API
else:
    # fallback
```

This project targets Anki **25.09** (Python 3.13). Do not add compatibility
shims for versions that are no longer in use.
