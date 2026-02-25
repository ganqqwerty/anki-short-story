# Architecture

This document describes the architectural decisions, module organization, and technical implementation details of the Anki Short Story add-on.

## Overview

Anki Short Story is built as a pure Python add-on that integrates with Anki's hook system and congrats page. It uses Jinja2 templates for both LLM prompts and HTML generation, vendored dependencies for portability, and pure functions for testability.

**Core workflow**: Select cards by strategy → Extract field data → Open story dialog popup → Generate story via LLM API on user request.

## Architectural Decisions

### 1. No Build Step (Python/Anki layer)

**Decision**: Anki loads Python add-ons directly from source. The Svelte UI inside `prompt_tab_ui/` requires a separate build step.

**Why**: Anki's add-on system imports `__init__.py` directly at runtime. No compilation or bundling is needed for Python code.

**Svelte build**: The Prompt tab UI is written in Svelte 5. After editing any file in `prompt_tab_ui/src/`, run:
```bash
cd prompt_tab_ui && npm run build
```
This regenerates the committed bundle files `addon/anki_short_story/templates/settings/prompt_tab_bundle.js` and `prompt_tab_bundle.css`. The committed bundles are loaded directly by the Python `settings/prompt_tab.py` module.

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

**Implementation**: Each tab in its own module inside `settings/` (`fields_tab.py`, `ai_tab.py`, `params_tab.py`, `tweaks_tab.py`).

**Benefits**:
- Organized, not overwhelming
- Easy to add new settings categories
- Each tab's code is independent and maintainable

**Trade-offs**:
- Slightly more complex initialization code
- Three separate files instead of one

### 5. Template-based HTML Generation

**Decision**: Use Jinja2 template files instead of Python string concatenation.

**Why**: Future features (regenerate button, word selection, TTS, clickable words) require complex HTML structure. String concatenation becomes unmaintainable.

**Structure**:
```
templates/
  story/                 — story generator UI
    story_generator.html  — complete UI with word tags, button, and JS
  components/            — reusable components
    card_tag.html         — single word tag with remove button
```

**Benefits**:
- Clean separation: Python prepares data, templates handle presentation
- Easy to modify UI without touching Python
- Reusable components (e.g., card_tag.html used in loop)
- Future features just add new templates

**Trade-offs**:
- Template files must be distributed with add-on
- Two places to look (Python logic + HTML templates)

### 6. Background Threading for LLM Calls

**Decision**: LLM API calls run in background threads, not main thread.

**Why**: API calls can take 2-10 seconds. Blocking the main thread would freeze Anki's UI.

**Implementation**: `bridge_handler.py` spawns `threading.Thread` for `call_llm()`.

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

**Implementation**: Button uses `pycmd('generate_story')`, handled via `StoryWebDialog._on_bridge_cmd()` which dispatches to `bridge_handler.py`.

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
- Dialog is modal (blocks interaction with Anki until closed)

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
- Fast tests (85 tests in ~0.1s)
- CI/CD friendly (no Anki installation needed)
- Easy to test edge cases (deleted cards, empty fields, etc.)

**Trade-offs**:
- Hook integration not tested (requires manual verification)
- DOM injection not tested (requires browser)
- Settings UI not tested (Qt widgets hard to mock)

## Module Responsibilities

### Entry Point

**`__init__.py`**
- Vendor path setup for Jinja2/MarkupSafe
- Optional debugger hook (`DEBUG_ANKI` environment variable)
- Hook registration: `overview_did_refresh`, `main_window_did_init`
- Menu setup: Tools → Anki Short Story → Short Story Settings
- Config action handler

### Config Migration

**`config_migration.py`** (config schema migration — deep merge + versioned changes)
- `deep_merge(defaults, user)` — Recursively merges user config into defaults
- `migrate_config(user_config, defaults)` — Deep-merges and runs versioned migration chain

### Core Logic

**`card_strategies.py`** (card selection — multiple strategies, no UI)
- `get_cards_by_strategy(col, strategy, limit, days_back, suspended, deck_id)` - Unified card selection
  - SQL strategies: `most_fails` (ease=1), `most_fails_hards` (ease=1,2)
  - FSRS strategies: `hardest` (difficulty), `fragile` (stability), `forgotten` (retrievability)
  - Returns: `[(card_id, metric_display), ...]` sorted by metric
- `extract_card_data_by_strategy(...)` - Combines strategy selection with field extraction
- `has_cards_by_strategy(col, days_back, suspended, deck_id)` - Lightweight existence check (LIMIT 1)
- `is_fsrs_enabled(col, deck_id)` - Check FSRS status for a deck

**`problematic_cards.py`** (card field extraction utilities — no HTML/UI)
- `extract_single_card(col, cid, metric, mappings)` - Extract fields for one card using config mappings
- `strip_html(text)` - Removes HTML tags with regex
- `CARD_FIELDS`, `CARD_FIELD_DESCRIPTIONS` - Constants used by prompt validation

### LLM Integration

**`llm.py`**
- `strip_llm_fences(text)` - Removes markdown code fences from LLM responses
  - Shared utility used by `prompt_enhancer` and `auto_mapping/parser`
- `call_llm(prompt, config)` - Dispatcher function
  - Routes to provider-specific function based on `config["provider"]`
  - Returns: LLM response text or None
- `_call_openai(...)` - OpenAI Chat Completions API
- `_call_gemini(...)` - Google Gemini API
- `_call_anthropic(...)` - Anthropic Messages API

**`prompt.py`**
- `render_prompt(card_data, template_str, extra_context=None)` - Renders Jinja2 prompt templates
  - Takes card data, template string, and optional extra_context dict for user-defined variables
  - Returns rendered prompt or None if template invalid

### UI

**`story_dialog.py`** (self-contained story dialog)
- `StoryWebDialog` - Modal dialog for story generation
  - Uses `AnkiWebView` with `_render_story_generator()`
  - Bridge command handling via `bridge_handler.dispatch_bridge_command()`
  - `open_if_cards(parent, deck_id)` - Class method: fetches cards, opens dialog if any exist, returns `True`/`False`
- `_render_story_generator(cards, tweaks)` - Renders standalone story generator HTML document

**`congrats_page.py`**
- `on_overview_did_refresh(overview)` - Hook callback when congrats page loads
  - Checks `show_story_on_congrats` setting (default: True)
  - Gets current deck ID
  - Delegates to `StoryWebDialog.open_if_cards()`
  - Tracks `_shown_this_session` flag to show dialog only once per session

**`reviewer_menu.py`**
- `setup_reviewer_menu()` - Registers hook for reviewer context menu
  - Adds "Generate Short Story" to reviewer's More menu
- `_generate_from_reviewer(reviewer)` - Delegates to `StoryWebDialog.open_if_cards()`

**`story_service.py`** (service layer — orchestrates card selection and story generation)
- `get_cards_for_story_with_strategy(col, config, strategy, period, suspended, deck_id)` - Get cards using configurable strategy
- `get_card_data_by_ids(col, config, card_ids)` - Extract field data for specific card IDs (used when user selects cards in UI)
- `generate_story(col, config, deck_id, card_data)` - Core story generation
  - Accepts pre-fetched `card_data` or queries using config defaults as fallback
  - Returns `(story, prompt, error)` tuple
  - Pure function, no UI dependencies
  - Called by both congrats page and reviewer dialog
- `refine_story(config, conversation, tweak)` - Refine story via conversation history

**`templates.py`** (generic rendering utilities)
- `render_template(template_name, **context)` - Renders HTML from template files
  - Initializes Jinja2 environment once (cached)
  - Loads templates from `addon/anki_short_story/templates/`
  - Returns: Rendered HTML or error message (if template fails)
- `safe_json_for_html(data)` - JSON encode data safe for HTML script tags

### Settings

**`settings/__init__.py`**
- `SettingsDialog` - Main dialog with 6 tabs
  - Lazy-loaded (only when user clicks Config)
  - Tabs: AI services, Prompt, Fields, TTS, Params, Tweaks
  - `accept()` method saves all tabs' config via `mw.addonManager.writeConfig()`

**`settings/fields_tab.py`**
- `create_fields_tab(config)` - Creates "Fields for the stories" tab
  - Iterates over all note types via `mw.col.models.all_names_and_ids()`
  - For each note type: QGroupBox with 3 dropdowns (Word, Definition, Sentence)
  - Returns: `(QWidget, field_rows)` where `field_rows` is used by `save_mappings()`
- `save_mappings(field_rows)` - Extracts mappings from UI widgets
  - Returns: `{model_id_str: {role: field_name}}`

**`settings/prompt_tab.py`** (Svelte-based prompt builder)
- `create_prompt_tab(config)` - Creates "Prompt" tab with embedded `AnkiWebView`
  - Loads the compiled Svelte bundle from `templates/settings/prompt_tab_bundle.js`
  - Injects current config as `window.__INITIAL_STATE__` before mounting
  - Registers `_on_bridge_cmd` to handle `prompt_*` bridge commands
- `handle_prompt_bridge_command(cmd, eval_fn, default_config)` - Pure dispatcher
  - `prompt_save_state:{json}` — fire-and-forget, updates module-level state
  - `prompt_validate:{json}` — calls `validate_template()`, responds via `onValidationResult`
  - `prompt_preview:{json}` — calls `render_prompt_preview()`, responds via `onPreviewResult`
  - `prompt_reset_defaults` — responds with defaults via `onDefaultsLoaded`
- `save_prompt_config()` — returns copy of last synced state (called by `accept()`)

**`settings/ai_tab.py`**
- `create_ai_services_tab(config)` - Creates "AI services" tab
  - API key input (password field)
  - Model input (text field)
  - Returns: `(QWidget, AIServicesWidgets)`
- `save_ai_config(widgets, existing_config)` - Extracts AI config from UI
  - Preserves `max_tokens` and `provider` from existing config
  - Returns: `{provider, api_key, model, prompt_template, max_tokens}`

**`settings/params_tab.py`**
- `create_params_tab(config)` - Creates "Story generation params" tab
  - Card limit combo box (5, 10, 15)
  - Days back input (0 = today only)
  - Show story on congrats checkbox (auto-open dialog after review)
  - Returns: `(QWidget, ParamsWidgets)`
- `save_params_config(widgets)` - Extracts params from UI
  - Returns: `{limit, days_back}`
- `get_show_story_on_congrats(widgets)` - Extracts show story toggle

**`settings/tweaks_tab.py`**
- Creates "Tweaks" tab for managing tweak buttons
- Each tweak has a label (button text) and prompt (sent to LLM)
- Tweak buttons appear after story generation for quick refinements

**`settings/fields_autodetect.py`**
- Helper for auto-detecting field mappings via LLM
- Used by `settings/fields_tab.py`

**`settings/autodetect_dialog.py`**
- Progress dialog for auto-detect operation
- Shows per-note-type detection status

### Prompt Utilities

**`prompt_validator.py`**
- Validates Jinja2 prompt templates for syntax errors and unknown variables
- Pure module — no aqt/anki imports

**`prompt_enhancer.py`**
- LLM-based improvement of prompt templates and tweak prompts
- Uses `strip_llm_fences()` from `llm.py` to clean LLM responses

### Auto Mapping

**`settings/auto_mapping/`** (package)
- LLM-based automatic field mapping — detects which note type fields correspond to target_word, definition, and target_sentence
- `mapper.py` - Orchestrates mapping for single or all note types
- `parser.py` - Parses and validates LLM JSON responses
- `prompt.py` - Constructs prompts for field detection
- `sampler.py` - Fetches sample cards for mapping context
- `types.py` - `FieldMapping` and `AutoMappingResult` data types

### Templates

**`templates/story/story_generator.html`**
- Self-contained story generator UI (used by both congrats page and reviewer dialog)
- Word tags with click-to-browse and remove functionality
- "Generate Story" button with loading state
- `#story-status` div (for "Generating..." messages)
- `#story-result` div (for LLM response)
- All JavaScript embedded (handles card selection, pycmd bridge calls)

**`templates/components/card_tag.html`**
- Interactive word tag with count badge
- Click to open card in Browser (via `pycmd('open_browser:...')`)
- X button to remove from selection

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

If `show_story_on_congrats` is enabled, `congrats_page.py` calls `StoryWebDialog.open_if_cards(mw, deck_id)`. The class method fetches cards via config defaults — if cards exist it opens the dialog, which renders the `story_generator.html` template in an `AnkiWebView`.

### 6. User Clicks "Generate Story"

Button's `pycmd('generate_story:[...]')` triggers Anki bridge with selected card IDs as JSON. `StoryWebDialog._on_bridge_cmd()` dispatches via `bridge_handler.dispatch_bridge_command()`.

### 7. Generate Story in Background

`bridge_handler` shows status message, spawns background thread that calls `generate_story()` from `story_service.py` (which extracts cards, renders prompt via Jinja2, calls LLM API), then injects response into #story-result via `webview.eval()` on main thread.

## Anki Integration Points

### Hooks Used

**`gui_hooks.overview_did_refresh`**
- **When**: Fires when overview (congrats page) loads or refreshes
- **Registered in**: `__init__.py`
- **Handler**: `on_overview_did_refresh(overview)` in `congrats_page.py`
- **Purpose**: Inject problematic cards HTML into congrats page

**`gui_hooks.main_window_did_init`**
- **When**: Fires when Anki's main window finishes initializing
- **Registered in**: `__init__.py`
- **Handler**: `_setup_menu()` in `__init__.py`
- **Purpose**: Add "Anki Short Story" submenu to Tools menu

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
        "limit": 10,              # number of words to include
        "strategy": "most_fails", # most_fails, most_fails_hards, hardest, fragile, forgotten
        "period": "today",        # today, yesterday, week, month, year
        "suspended": "exclude"    # exclude, include, only
    },
    "prompt_variables": [    # user-defined variables for the prompt template
        {"name": "Genre", "values": ["adventure", "comedy", "drama"]},
        {"name": "Setting", "values": ["a city", "a forest", "a school"]}
        # On each generation, one value per variable is chosen randomly
        # and injected into the Jinja2 template context (e.g. {{ Genre }})
    ],
    "show_story_on_congrats": true,  # auto-open story dialog after review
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

**`test_problematic_cards.py`**
- `strip_html()` - HTML stripping correctness

**`test_prompt.py`** (9 tests)
- `render_prompt()` - Jinja2 prompt rendering
  - Simple templates
  - Loops with `{% for %}`
  - Conditionals with `{% if %}`
  - Loop variables (`loop.last`, `loop.index`)
  - Invalid syntax handling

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

1. **Anthropic API support** - `llm.py:45` has TODO comment
2. **Story regeneration button** - Regenerate with different wording
3. **Word exclusion UI** - Checkbox to exclude specific words
4. **Adjust story length** - "Longer" and "Shorter" buttons
5. **TTS playback** - Text-to-speech button for the story
6. **Clickable words** - Words in story link to their cards in browser

### Template System Design for Future

Planned template files: `story_controls.html` (regenerate/longer/shorter/TTS buttons), `word_selector.html` (checkboxes for word inclusion).

Custom Jinja2 filters: Can register functions in `_env.filters` (e.g., `make_clickable` filter to wrap target words in pycmd links).

## File Organization Principles

### Separation of Concerns
- **Card selection** (`card_strategies.py`) separated from **field extraction** (`problematic_cards.py`), **service orchestration** (`story_service.py`), and **UI** (`story_dialog.py`, `congrats_page.py`, `reviewer_menu.py`)
- All card selection routes through a single path: `card_strategies` → `story_service` → UI
- **Settings** split into `settings/` package with tab files (fields, AI, params, tweaks, TTS)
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

Module layering is enforced by two complementary tools.

### Import linter (declarative contracts)

`import-linter` (`pyproject.toml` under `[tool.importlinter]`) provides human-readable contracts
that declare which modules must not directly import which other modules. It uses static analysis
(no imports executed) and operates on direct, non-transitive import relationships.

```bash
PYTHONPATH=addon $UV run lint-imports
```

| Contract | Rule | What it catches |
|----------|------|----------------|
| `pure-and-bridge-no-upper-layers` | 2, 8 | Pure/bridge directly importing UI or settings-layer module |
| `settings-tabs-no-ui-or-bridge` | 3, 7 | Settings tab directly importing UI or `bridge_handler` |
| `no-direct-core-logic` | 6 | UI/bridge/settings tab directly importing `llm` or `prompt` |
| `bridge-py-no-sibling-tabs` | 13 | `settings/bridge.py` directly importing sibling settings-tab |

All contracts use `allow_indirect_imports = true` (only direct 1-hop imports checked) and
`exclude_type_checking_imports = true` (ignores `if TYPE_CHECKING:` imports).

### AST-based tests (granular rules)

`tests/test_architecture/` parses source files with Python's `ast` module and verifies import
rules at the AST level. This catches violations that import-linter cannot express:

**Layer classification** (defined in `tests/test_architecture/conftest.py`):

| Layer | Modules | May import aqt/anki at module level? |
|-------|---------|--------------------------------------|
| Pure logic | `llm`, `prompt`, `templates`, `story_service`, `problematic_cards`, `card_strategies`, `config_migration`, `settings.auto_mapping`, `prompt_validator`, `prompt_enhancer`, `tts` | No |
| Bridge | `bridge_handler` | No (lazy imports in functions OK) |
| UI | `congrats_page`, `reviewer_menu`, `story_dialog` | Yes |
| Settings | `settings` | Yes |
| Settings tabs | `settings.params_tab`, `settings.tweaks_tab`, `settings.tts_tab`, `settings.bridge`, `settings.initial_state` | Yes |
| Entry point | `__init__` | Yes |

Additional rules checked at ALL import scopes (including lazy/function-level):
- **Rule 6**: UI + bridge + settings tabs must not import core logic (`llm`, `prompt`) — forces business logic through `story_service` or `settings.auto_mapping`
- **Rule 7**: Settings tabs must not import UI modules — prevents coupling between settings and UI
- **Rule 8**: Pure modules must not import bridge modules — keeps data/logic layer independent of command routing

Run with `$UV run pytest tests/test_architecture/ -v`. When adding a new module, classify it into a layer set in `tests/test_architecture/conftest.py` — the completeness test will fail until you do. Also update the relevant import-linter contracts in `pyproject.toml`.

## References

- **Anki API**: `~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages/`
  - `aqt/gui_hooks.py` - Hook signatures
  - `aqt/main.py` - AnkiQt (mw) API
  - `anki/collection.py` - Collection API
- **Jinja2 Docs**: https://jinja.palletsprojects.com/
- **OpenAI API**: https://platform.openai.com/docs/api-reference
