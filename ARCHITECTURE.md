# Architecture

This document describes the architectural decisions, module organization, and technical implementation details of the Anki Short Story add-on.

## Overview

Anki Short Story is built as a pure Python add-on that integrates with Anki's hook system and congrats page. It uses Jinja2 templates for both LLM prompts and HTML generation, vendored dependencies for portability, and pure functions for testability.

**Core workflow**: Select cards by strategy → Extract field data → Open story dialog popup → Generate story via LLM API on user request.

## Architectural Decisions

### 1. No Build Step (Python/Anki layer)

**Decision**: Anki loads Python add-ons directly from source. The Svelte UI inside `settings_ui/` requires a separate build step.

**Why**: Anki's add-on system imports `__init__.py` directly at runtime. No compilation or bundling is needed for Python code.

**Svelte build**: All 6 settings tabs are written in Svelte 5. After editing any file in `settings_ui/src/`, run:
```bash
cd settings_ui && npm run build
```
This regenerates the committed bundle files `addon/anki_short_story/templates/settings/settings_bundle.js` and `settings_bundle.css`. The committed bundles are loaded directly by `settings/__init__.py`.

**Benefits** (Python layer):
- Fast iteration - edit and restart Anki to see changes
- No build tools required
- Simple deployment (just copy Python files)

**Trade-offs**:
- Svelte UI requires `npm run build` after any JS/Svelte changes
- Bundle files must be committed to git (not gitignored)
- Limited to Python 3.13 features (Anki's bundled version)

### 2. Jinja2 for Templating

**Decision**: Use Jinja2 for both LLM prompt rendering and HTML generation.

**Why**:
- Separation of concerns (logic vs. presentation)
- User-editable prompt templates (stored in config)
- Maintainable HTML without string concatenation
- Support for includes, conditionals, loops

**Used in**:
- `prompt.py` - Renders LLM prompts from user-editable templates
- `templates.py` - Renders HTML from template files

**Benefits**:
- Easy to add UI features (buttons, controls) without code changes
- Templates can be edited without understanding Python
- Automatic HTML escaping prevents XSS
- Reusable components via `{% include %}`

**Trade-offs**:
- Small performance overhead (mitigated by Jinja2's caching)
- Additional dependency (but Anki already bundles Jinja2)

### 3. Vendored Dependencies

**Decision**: Bundle Jinja2 and MarkupSafe in `vendor/` directory.

**Why**: Anki add-ons cannot use pip at runtime. All dependencies must be included with the add-on.

**Implementation**: See `__init__.py` vendor path setup at module load.

**Benefits**:
- No user installation required
- Version locked (no dependency conflicts)
- Works offline

**Trade-offs**:
- Larger add-on size (~200KB for Jinja2 + MarkupSafe)
- Must manually update vendored dependencies

### 4. Tabbed Settings UI

**Decision**: Settings organized into 6 tabs instead of single page.

**Structure**:
1. **AI services** - API key, model, provider
2. **Prompt** - Jinja2 prompt template + user-defined variables (Svelte webview)
3. **Fields for the stories** - Note type field mappings (with auto-detect)
4. **Text-to-Speech** - TTS provider, voice, and settings
5. **Story generation params** - Card limit, days back, strategy
6. **Tweaks** - Configurable tweak buttons for story refinement

**Why**: Too many settings for a single dialog. Tabs provide logical grouping.

**Implementation**: All tabs are implemented as a single Svelte 5 webview bundle (`settings_bundle.{js,css}`). Python side is a pure shell (`settings/__init__.py`) that builds initial state and dispatches bridge commands via `settings/commands.py`.

**Benefits**:
- Organized, not overwhelming
- Easy to add new settings categories
- Each tab's code is independent and maintainable

**Trade-offs**:
- Slightly more complex initialization code
- Three separate files instead of one

### 5. Svelte-based UI Generation

**Decision**: Use Svelte 5 compiled bundles for both the story dialog and settings dialog.

**Why**: Complex interactive UIs (card controls, async story generation, TTS, tweaks) are better served by a component framework than Jinja2 templates or string concatenation.

**Structure**:
```
story_ui/src/             — Svelte 5 + TypeScript source for story dialog
  components/             — UI components (NormalMode, HoboMode, CardList, etc.)
  lib/                    — bridge.ts, async-jobs.ts, types.ts
settings_ui/src/          — Svelte 5 + TypeScript source for settings dialog

templates/
  story_svelte/           — compiled story bundle (story_bundle.js, story_bundle.css)
  settings/               — compiled settings bundle (settings_bundle.js, settings_bundle.css)
```

**How it works**: Python builds a `window.__INITIAL_STATE__` JSON object (`story_initial_state.py`) and inlines the compiled JS+CSS bundle into an HTML shell. The Svelte app mounts on `<div id="app">` and communicates back to Python via the `async_cmd:` bridge pattern.

**Benefits**:
- Component-based UI with reactive state management
- TypeScript for type safety, ESLint rules enforce bridge discipline
- Same pattern for both settings and story dialog
- Bundle files are committed — no Node.js needed for Anki users

**Trade-offs**:
- Requires Node.js for development (`python3 scripts/dev.py setup`)
- Must rebuild bundles after source changes (`python3 scripts/dev.py build`)

### 6. Background Threading for LLM Calls

**Decision**: LLM API calls run in background threads, not main thread.

**Why**: API calls can take 2-10 seconds. Blocking the main thread would freeze Anki's UI.

**Implementation**: `story_dialog_commands.py` spawns `threading.Thread` for `call_llm_v2()` (via `story_service.generate_story()`).

**Benefits**:
- UI remains responsive during API calls
- User can continue using Anki while story generates
- Status updates via `web.eval()` don't block

**Trade-offs**:
- Must handle thread safety (though minimal shared state)
- Errors in thread don't automatically surface in UI (must catch and display)

### 7. Bridge Commands for JS-Python Communication

**Decision**: Use Anki's `pycmd()` bridge for user interactions.

**Why**: Anki's congrats page is a SvelteKit app. JavaScript must communicate with Python add-on code.

**Implementation**: Button uses `pycmd('generate_story')`, handled via `StoryWebDialog._on_bridge_cmd()` which dispatches to `story_dialog_commands.handle_story_command()`.

**Benefits**:
- Clean integration with Anki's modern UI
- No complex IPC mechanism needed
- Standard Anki pattern (used by many add-ons)

**Trade-offs**:
- Bridge is one-way (JS → Python); updates require `web.eval()`

### 8. Story Dialog Popup on Congrats

**Decision**: Open a `StoryWebDialog` popup when a review session ends, instead of injecting HTML into the congrats page DOM.

**Why**: DOM injection into Anki's SvelteKit congrats page was fragile (dependent on CSS class names, required polling, manual `<script>` eval). A standalone dialog reuses the same `StoryWebDialog` already used from the reviewer More menu.

**Implementation**: `congrats_page.py` hooks `overview_did_refresh`, checks `show_story_on_congrats` setting, fetches cards, and opens `StoryWebDialog.exec()`.

**Benefits**:
- No dependency on SvelteKit internals or DOM structure
- Single code path for story dialog (shared with reviewer menu)
- Configurable via settings checkbox (can be disabled)
- No JavaScript polling or manual script evaluation

**Trade-offs**:
- Story is in a separate window rather than inline on the congrats page
- Dialog is non-modal (`setModal(False)`) — user can continue using Anki while story generates

### 9. Minimal External Dependencies

**Decision**: Use Python stdlib wherever possible. Only vendor Jinja2.

**Why**: Reduce conflicts with other Anki add-ons and Anki itself.

**Strategy**:
- HTTP requests: `urllib.request` (stdlib) instead of `requests` library
- JSON: `json` module (stdlib)
- Threading: `threading` module (stdlib)
- Jinja2: Vendored (unavoidable, needed for templates)

**Benefits**:
- Stability (stdlib is battle-tested)
- No dependency conflicts
- Smaller add-on size
- Easier to maintain (fewer version bumps)

**Trade-offs**:
- `urllib` is more verbose than `requests`
- Must write boilerplate code for common patterns

### 10. Pure Function Testing

**Decision**: Core logic functions are pure and testable without Anki.

**Why**: Tests should run fast and without Anki installation. Pure functions are easier to test.

**Strategy**:
- `conftest.py` mocks `aqt`, `aqt.qt`, `aqt.utils`, `aqt.gui_hooks`
- Pure functions in `problematic_cards.py` take `Collection` as parameter
- Test helper `_col()` creates mock collections with test data

**Benefits**:
- Fast tests (~300+ tests in ~1s)
- CI/CD friendly (no Anki installation needed)
- Easy to test edge cases (deleted cards, empty fields, etc.)

**Trade-offs**:
- Hook integration not tested (requires manual verification)
- DOM injection not tested (requires browser)
- Settings command/UI logic is tested via Vitest (`settings_ui/tests/`); Qt shell wiring requires manual verification

## Module Responsibilities

See `tests/test_architecture/conftest.py` for layer definitions and `pyproject.toml` `[tool.importlinter]` for architecture contracts.

## Data Flow

### 1. User Finishes Review Session

`gui_hooks.overview_did_refresh` fires when congrats page loads, calls `on_overview_did_refresh()` in `congrats_page.py`.

### 2. Get Current Deck ID

`overview.mw.col.decks.get_current_id()` retrieves current deck to filter problematic cards.

### 3. Select Cards by Strategy

`card_strategies.get_cards_by_strategy()` selects cards using the configured strategy (default: `most_fails`). SQL strategies query revlog; FSRS strategies use card memory state. Returns `[(card_id, metric), ...]`.

### 4. Extract Card Data

`story_service.get_cards_for_story_with_strategy()` combines strategy selection with field extraction via `problematic_cards.extract_single_card()`. Checks config mappings for note type, strips HTML, replaces empty fields with "(empty)". Returns list of dicts with word/definition/sentence/again_count.

### 5. Open Story Dialog

If `show_story_on_congrats` is enabled, `congrats_page.py` calls `StoryWebDialog.open_if_cards(mw, deck_id)`. The class method fetches cards via config defaults — if cards exist it opens the dialog, which renders the Svelte bundle via `_render_story_html()` in an `AnkiWebView`.

### 6. User Clicks "Generate Story"

The Svelte UI sends `async_cmd:{"op":"generate_story","payload":{"card_ids":[...]}}` via `bridge.ts`. `StoryWebDialog._on_bridge_cmd()` dispatches via `story_dialog_commands.handle_story_command()` → `_handle_async_cmd()`.

### 7. Generate Story in Background

`_handle_async_cmd` spawns a background thread that runs `_op_generate_story()`, which calls `generate_story()` from `story_service.py` (extracts cards, renders prompt via Jinja2, calls LLM API). On completion, it sends the result back to the Svelte UI via `window.onAsyncDone()` on the main thread.

## Anki Integration Points

### Hooks Used

**`gui_hooks.overview_did_refresh`**
- **When**: Fires when overview (congrats page) loads or refreshes
- **Registered in**: `__init__.py`
- **Handler**: `on_overview_did_refresh(overview)` in `congrats_page.py`
- **Purpose**: Open `StoryWebDialog.open_if_cards()` when a review session ends (if `show_story_on_congrats` is enabled)

**`gui_hooks.overview_will_render_bottom`**
- **When**: Filter hook that fires when the overview bottom bar is rendered
- **Registered in**: `__init__.py`
- **Handler**: `on_overview_will_render_bottom(text, context)` in `congrats_page.py`
- **Purpose**: Add a "Generate Short Story" button to the overview bottom bar

**`gui_hooks.main_window_did_init`**
- **When**: Fires when Anki's main window finishes initializing
- **Registered in**: `__init__.py`
- **Handlers**: 5 callbacks registered — `_migrate_config`, `_setup_file_logging`, `_apply_log_level`, `_setup_menu`, `_cleanup_tts_temp`
- **Purpose**: Config migration, logging setup, Tools menu item, TTS temp file cleanup

### Anki APIs Used

**Config Storage**
- `mw.addonManager.getConfig(__name__)` - Load config
- `mw.addonManager.writeConfig(__name__, config)` - Save config

**SQL Queries**
- `mw.col.db.all(sql, *params)` - Execute SQL, return all rows

**Card Retrieval**
- `mw.col.get_card(card_id)` - Get card object
- `card.note()` - Get note from card
- `note.mid` - Model (note type) ID
- `note.fields` - List of field values

**Note Type Lookup**
- `mw.col.models.get(model_id)` - Get model dict
- `model["flds"]` - List of field dicts
- `mw.col.models.all_names_and_ids()` - All note types

**Deck Operations**
- `mw.col.decks.get_current_id()` - Current deck ID

**Web Bridge**
- `webview.eval(js_code)` - Execute JavaScript in webview
- `webview.set_bridge_command(handler, context)` - Handle pycmd() calls from JS

**Day Cutoff**
- `mw.col.sched.day_cutoff` - Timestamp when "today" started

### SvelteKit Integration

Anki 25.09+ uses SvelteKit for the congrats page. The story dialog avoids SvelteKit entirely — it opens a standalone `QDialog` with its own `AnkiWebView`, so there is no dependency on the congrats page DOM structure.

## Config Structure

Configuration is stored via `mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__))`:

```python
{
    "_config_version": 1,        # config schema version (see Config Migration below)
    "mappings": {
        "<model_id_str>": {  # str(note.mid)
            "target_word": "field_name",
            "definition": "field_name",
            "target_sentence": "field_name"
        },
        # ... one entry per configured note type
    },
    "llm": {
        "provider": "openai",  # or "anthropic", "gemini"
        "api_key": "sk-...",
        "model": "gpt-4o-mini",
        "prompt_template": "...",  # Jinja2 template string
        "max_tokens": 1000
    },
    "card_selection": {
        "limit": 10,                   # number of words to include
        "strategy": "most_fails",      # most_fails, most_fails_hards, hardest, fragile, forgotten
        "days_back": 0,                # 0 = today only, 1 = today + yesterday, etc.
        "suspended": "exclude",        # exclude, include, only
        "randomize_order": false       # shuffle order before truncating to limit
    },
    "tts": {
        "provider": "",                # openai, elevenlabs, gemini, or "" to disable
        "openai": {"api_key": "", "voice": "alloy", "model": "gpt-4o-mini-tts"},
        "elevenlabs": {"api_key": "", "voice_id": "", "voice_name": ""},
        "gemini": {"api_key": "", "voice": "Kore", "model": "gemini-2.5-flash-preview-tts"}
    },
    "prompt_variables": [    # user-defined variables for the prompt template
        {"name": "Genre", "values": ["adventure", "comedy", "drama"]},
        {"name": "Setting", "values": ["a city", "a forest", "a school"]}
        # On each generation, one value per variable is chosen randomly
        # and injected into the Jinja2 template context (e.g. {{ Genre }})
    ],
    "show_story_on_congrats": true,  # auto-open story dialog after review
    "always_show_hobo_mode": false,  # show Hobo Mode even when API key is set
    "clickable_words_in_story": true, # make target words in story clickable
    "tweaks": [              # tweak buttons shown after story generation
        {"label": "Shorter", "prompt": "Make the story shorter"},
        {"label": "Simpler", "prompt": "Use simpler vocabulary"}
    ],
    "debug_logging": false   # enable DEBUG level logging (requires restart)
}
```

**Accessing config**:
- Field mappings: `config.get("mappings", {})`
- LLM settings: `config.get("llm", {})`
- Card selection: `config.get("card_selection", {})`
- Prompt variables: `config.get("prompt_variables", [])`
- Show story on congrats: `config.get("show_story_on_congrats", True)`
- Always show hobo mode: `config.get("always_show_hobo_mode", False)`
- Clickable words: `config.get("clickable_words_in_story", True)`
- Tweaks: `config.get("tweaks", [])`
- Debug logging: `config.get("debug_logging", False)`

**Default config**: `addon/anki_short_story/config.json`

### Config Migration

Anki's `getConfig()` does a **shallow merge** of `config.json` (defaults) with `meta.json` (user overrides) — top-level keys only. When a new version adds a nested key (e.g. `tts.gemini`), users who already have a saved `tts` block silently lose the new default.

`config_migration.py` fixes this with two mechanisms:

1. **Deep merge**: Recursively merges defaults into the user config so new nested keys appear automatically. User values always win; keys not in defaults (e.g. user-specific `mappings` entries) are preserved.

2. **Versioned migration chain**: A `_config_version` integer tracks the config schema version. When the schema needs structural changes (renaming keys, restructuring sections), a migration step handles the transformation.

**Startup flow**: `main_window_did_init` → `_migrate_config()` → deep-merge defaults → run version chain → write back if changed.

**Adding a new migration**:
1. Increment `CURRENT_CONFIG_VERSION` in `config_migration.py`
2. Add an `if version < N:` block in `migrate_config()` with the transformation
3. Update `_config_version` in `config.json` to match

**Note**: `_config_version` is a config *schema* version, completely separate from the release version in `pyproject.toml`.

## Testing Strategy

### What's Tested (Automated)

There are ~26 Python test files covering pure logic, service orchestration, bridge commands, architecture boundaries, and settings. Key areas:

- **Card selection**: `test_card_strategies.py` — SQL and FSRS strategy correctness
- **Field extraction**: `test_problematic_cards.py` — `strip_html()`, field extraction edge cases
- **Story generation**: `test_story_service.py` — story generation, card filtering, error handling
- **Bridge commands**: `test_story_dialog_commands.py`, `test_settings_commands.py` — command parsing, dispatch
- **Prompt rendering**: `test_prompt.py`, `test_prompt_validator.py`, `test_prompt_tab.py` — Jinja2 templates, validation, preview
- **LLM integration**: `test_llm.py` — provider dispatch, error handling (mocked HTTP)
- **TTS integration**: `test_tts.py` — provider dispatch (mocked HTTP)
- **Config migration**: `test_config_migration.py` — deep merge, versioned migrations
- **Settings**: `test_settings_defaults.py`, `test_settings_respected.py`, `test_settings_bridge_ops.py`, `test_settings_orphans.py`, `test_reset_defaults.py`
- **Architecture**: `tests/test_architecture/` — 14 active rules enforcing layer boundaries
- **Svelte UI**: `settings_ui/tests/` — 12 Vitest test files covering all 6 tabs and shared components

### What's Not Tested (Manual)

**Hook Integration**
- `overview_did_refresh` firing
- Story dialog opening
- **Why not tested**: Requires Anki running
- **Manual verification**: Finish review, check story dialog appears

**LLM API Calls**
- HTTP requests to OpenAI
- Error handling (network, API, rate limits)
- **Why not tested**: External dependency, costs money
- **Manual verification**: Click "Generate Story", check response

**Settings Dialog UI**
- Qt widget creation
- Tab switching
- Config saving
- **Why not tested**: Qt widgets hard to mock
- **Manual verification**: Open settings, map fields, save, reopen

### Mock Strategy

`conftest.py` injects mock modules into `sys.modules` before tests run. Creates real module for `aqt.qt` (to support `from aqt.qt import *`), MagicMock for other aqt/anki modules. Test helper `_col()` in `test_problematic_cards.py` builds mock Collections with configurable cards, models, and db results.

**Benefits**:
- Tests run without Anki (fast, CI-friendly)
- Easy to test edge cases (deleted cards, missing models)
- No side effects (no actual database changes)

## Future Enhancements

### Planned Features (from code TODOs)

1. **Story regeneration button** - Regenerate with different wording
2. **Word exclusion UI** - Checkbox to exclude specific words

### Template System Design for Future

Planned template files: `story_controls.html` (regenerate/longer/shorter/TTS buttons), `word_selector.html` (checkboxes for word inclusion).

Custom Jinja2 filters: Can register functions in `_env.filters` (e.g., `make_clickable` filter to wrap target words in pycmd links).

## File Organization Principles

### Separation of Concerns
- **Card selection** (`card_strategies.py`) separated from **field extraction** (`problematic_cards.py`), **service orchestration** (`story_service.py`), and **UI** (`story_dialog.py`, `congrats_page.py`, `reviewer_menu.py`)
- All card selection routes through a single path: `card_strategies` → `story_service` → UI
- **Settings** in `settings/` package: pure shell (`__init__.py`), command dispatcher (`commands.py`), initial state builder (`initial_state.py`), and Svelte bundle in `templates/settings/`
- **Templates** separate from Python (`.html` files)
- **Rendering** (`templates.py`) is generic; business-specific rendering lives in the UI module that needs it

### Module Independence
- `card_strategies.py` encapsulates all selection algorithms (SQL and FSRS), fully testable
- `problematic_cards.py` provides field extraction utilities, no selection logic
- `prompt.py` is standalone (no Anki dependencies)
- `llm.py` is API-agnostic dispatcher (easy to add providers)

### Configuration-Driven
- Field mappings in config, not hardcoded
- Prompt templates in config (user-editable)
- Card selection params in config
- LLM provider/model in config

## Development Workflow

1. **Edit code** in `addon/anki_short_story/`
2. **Changes reflected immediately** via symlink (no copy step)
3. **Restart Anki** to reload add-on (Anki doesn't auto-reload)
4. **Test changes** by finishing a review session
5. **Run tests**: `uv run pytest` (from project root)
6. **Run linter**: `uv run ruff check`

**Debugging**:
- See [DEBUGGING.md](DEBUGGING.md) for full guide
- Quick: Add `from aqt.utils import showInfo; showInfo("debug value")`
- Advanced: Use VS Code + debugpy (set `DEBUG_ANKI=1`)

## Debugging Options

See [DEBUGGING.md](DEBUGGING.md) for detailed debugging guide.

**Quick reference**:
- **Anki error popups** - Automatic on crashes, full traceback
- **`showInfo("value")`** - Quick value inspection
- **`print("value")`** - Launch Anki from terminal to see stdout
- **VS Code + debugpy** - Full breakpoints (set `DEBUG_ANKI=1` before launch)


## Security Considerations

### API Key Storage
- Stored in Anki config (plaintext)
- Config file location: `~/Library/Application Support/Anki2/<profile>/addons21/config.json`
- **Risk**: File readable by user (acceptable for desktop app)
- **Future**: Consider OS keychain integration (platform-specific)

### HTML Injection
- Jinja2 autoescape enabled (`select_autoescape(['html', 'xml'])`)
- Prevents XSS from card fields
- User-controlled prompt templates: Not escaped (intentional, for flexibility)

### SQL Injection
- `db.all(sql, *params)` uses parameterized queries
- No user input directly in SQL strings
- **Safe** from SQL injection

## Automated Enforcement

Module layering and code quality are enforced by multiple tools. All except mutmut run as part of the `check` gate.

### Static analysis tools

| Tool | What it checks | Command |
|------|---------------|---------|
| **ruff** | Undefined names, unused imports, mutable defaults, complexity | `python3 scripts/dev.py lint` |
| **mypy** | Type errors, wrong types, missing returns, bad calls | `python3 scripts/dev.py typecheck` |
| **bandit** | Security issues: subprocess injection, eval, hardcoded passwords | `python3 scripts/dev.py security` |
| **vulture** | Dead code: unused functions, variables, imports | `python3 scripts/dev.py deadcode` |
| **deptry** | Unused/missing/transitive dependencies | `python3 scripts/dev.py deps` |
| **radon** | Cyclomatic complexity (grade C+ flagged) | `python3 scripts/dev.py complexity` |
| **import-linter** | Module boundary contracts (see below) | `python3 scripts/dev.py arch` |
| **pytest-randomly** | Test order randomization (auto-active, catches hidden dependencies) | _(no separate command)_ |
| **mutmut** | Mutation testing (opt-in, not in check gate) | `python3 scripts/dev.py muttest` |

Module layering is enforced by two complementary tools.

### Import linter (declarative contracts)

`import-linter` (`pyproject.toml` under `[tool.importlinter]`) provides human-readable contracts
that declare which modules must not directly import which other modules. It uses static analysis
(no imports executed) and operates on direct, non-transitive import relationships.

```bash
python3 scripts/dev.py arch
```

| Contract | Rule | What it catches |
|----------|------|----------------|
| `pure-no-upper-layers` | 2 | Pure module directly importing UI or settings-layer module |
| `settings-tabs-no-ui-or-bridge` | 7 | Settings tab directly importing UI module |
| `no-direct-core-logic` | 6 | UI/settings tab directly importing `llm` or `prompt` |
| `settings-commands-no-sibling-tabs` | 13 | `settings/commands.py` directly importing `settings/initial_state.py` |

Contract `no-direct-core-logic` uses `allow_indirect_imports = true` (only direct 1-hop imports checked for that contract). All others use strict transitive checking (no `allow_indirect_imports`). All contracts use `exclude_type_checking_imports = true`.

### AST-based tests (granular rules)

`tests/test_architecture/` parses source files with Python's `ast` module and verifies import
rules at the AST level. This catches violations that import-linter cannot express:

**Layer classification** (defined in `tests/test_architecture/conftest.py`):

| Layer | Modules | May import aqt/anki at module level? |
|-------|---------|--------------------------------------|
| Pure logic | `llm`, `prompt`, `templates`, `story_service`, `problematic_cards`, `card_strategies`, `config_migration`, `settings.auto_mapping`, `prompt_validator`, `prompt_enhancer`, `tts`, `db_helpers`, `hobo_mode`, `errors`, `_version` | No |
| UI | `congrats_page`, `reviewer_menu`, `story_dialog`, `story_dialog_commands`, `deck_browser_menu` | Yes |
| Settings | `settings` | Yes |
| Settings tabs | `settings.commands`, `settings.initial_state` | Yes |
| Entry point | `__init__` | Yes |

Additional rules:
- **Rule 6** (all scopes): UI + settings tabs must not import core logic (`llm`, `prompt`) — forces business logic through `story_service` or `settings.auto_mapping`
- **Rule 7** (all scopes): Settings tabs must not import UI modules — prevents coupling between settings and UI
- **Rule 9**: All settings keys in `config.json` must be referenced in code and vice versa (no orphans)
- **Rule 10**: Database access (`col.db`, `col.models`, etc.) restricted to PURE layer — UI must use `db_helpers`
- **Rule 11**: `settings/__init__.py` must not contain `QTabWidget`, `QDialogButtonBox`, or tab factory calls
- **Rule 12**: Deleted tab files (all 7 pre-Svelte Python tab modules) must not exist
- **Rule 13** (all scopes): `settings/commands.py` must only import from PURE layer
- **Rule 14**: Leaf modules (`_version`, `errors`) must have zero addon imports

Note: Rules 2, 3, 8 were active before the Svelte migration and have been removed (their enforcement was dissolved with the BRIDGE layer and tab module cleanup).

Run with `python3 scripts/dev.py test` (architecture tests are included in the test suite). When adding a new module, classify it into a layer set in `tests/test_architecture/conftest.py` — the completeness test will fail until you do. Also update the relevant import-linter contracts in `pyproject.toml`.

## References

- **Anki API**: `~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages/`
  - `aqt/gui_hooks.py` - Hook signatures
  - `aqt/main.py` - AnkiQt (mw) API
  - `anki/collection.py` - Collection API
- **Jinja2 Docs**: https://jinja.palletsprojects.com/
- **OpenAI API**: https://platform.openai.com/docs/api-reference
