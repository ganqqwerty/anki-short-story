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

### Entry Point

**`__init__.py`**
- Vendor path setup for Jinja2/MarkupSafe
- Optional debugger hook (`DEBUG_ANKI` environment variable)
- Hook registration: `overview_did_refresh`, `overview_will_render_bottom`, `main_window_did_init`
- `main_window_did_init` registers 5 callbacks: `_migrate_config`, `_setup_file_logging`, `_apply_log_level`, `_setup_menu`, `_cleanup_tts_temp`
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
- `call_llm_v2(prompt, config)` - Dispatcher function
  - Routes to provider-specific function based on `config["provider"]`
  - Returns: `LLMResult` (content on success, error on failure)
- `_call_openai(...)` - OpenAI Chat Completions API
- `_call_gemini(...)` - Google Gemini API
- `_call_anthropic(...)` - Anthropic Messages API

**`prompt.py`**
- `render_prompt(card_data, template_str, extra_context=None)` - Renders Jinja2 prompt templates
  - Takes card data, template string, and optional extra_context dict for user-defined variables
  - Returns rendered prompt or None if template invalid

### UI

**`story_dialog.py`** (self-contained story dialog)
- `StoryWebDialog` - Non-modal dialog for story generation (`setModal(False)`)
  - Uses `AnkiWebView` with `_render_story_generator()`
  - Bridge command handling via `story_dialog_commands.handle_story_command()`
  - `open_if_cards(parent, deck_id)` - Class method: fetches cards, opens dialog if any exist, returns `True`/`False`
- `_render_story_generator(cards, tweaks)` - Renders standalone story generator HTML document

**`congrats_page.py`**
- `on_overview_did_refresh(overview)` - Hook callback when congrats page loads
  - Checks `show_story_on_congrats` setting (default: True)
  - Gets current deck ID
  - Delegates to `StoryWebDialog.open_if_cards()`
  - Tracks `_shown_this_session` flag to show dialog only once per session
- `on_overview_will_render_bottom(text, context)` - Filter hook callback
  - Adds a "Generate Short Story" button to the Anki overview bottom bar (both deck overview and congrats screen)

**`reviewer_menu.py`**
- `setup_reviewer_menu()` - Registers hook for reviewer context menu
  - Adds "Generate Short Story" to reviewer's More menu
- `_generate_from_reviewer(reviewer)` - Delegates to `StoryWebDialog.open_if_cards()`

**`deck_browser_menu.py`**
- `setup_deck_browser_menu()` - Registers hook for deck browser context menu
  - Adds "Generate Short Story" to the deck context menu
- `_generate_for_deck(deck_id)` - Delegates to `StoryWebDialog.open_if_cards()`

**`story_dialog_commands.py`** (UI layer — pycmd() dispatcher for story dialog)
- `handle_story_command(cmd, webview, col, config)` - Single dispatch point for all pycmd() commands from the story Svelte UI
  - `generate_story:[ids]` — spawns background thread, calls `generate_story()` from `story_service`
  - `tweak_story:{json}` — spawns background thread, calls `refine_story()` from `story_service`
  - `refresh_cards` — re-renders the story generator with fresh card data
  - `play_tts:{text}` — generates and plays TTS audio via `tts.py`
  - `open_browser:{card_id}` — opens the Anki Browser filtered to the card
  - `open_settings` — opens the settings dialog

**`story_service.py`** (service layer — PURE module, orchestrates card selection and story generation)
- `get_cards_for_story_with_strategy(col, config, strategy, days_back, suspended, deck_id)` - Get cards using configurable strategy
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
- `SettingsDialog` - Pure QDialog + AnkiWebView shell (Svelte bundle renders all 6 tabs)
  - Lazy-loaded (only when user clicks Config)
  - Loads `settings_bundle.{js,css}` from `templates/settings/`
  - Injects `window.__INITIAL_STATE__` via `settings/initial_state.py`
  - Dispatches bridge commands via `settings/commands.py`
  - `accept()` writes config via `mw.addonManager.writeConfig()`

**`settings/commands.py`** (SETTINGS_TAB layer)
- `handle_settings_command(cmd, eval_fn, dialog)` - Single dispatch point for all pycmd() commands from the settings Svelte UI
  - Handles save, validate, preview, auto-map, TTS voice listing, and async job management
  - Imports from PURE layer only (no UI or sibling settings modules)

**`settings/initial_state.py`** (SETTINGS_TAB layer)
- `build_initial_state(config, col)` - Builds the `window.__INITIAL_STATE__` JSON blob
  - Collects config, note types, LLM provider metadata, TTS provider metadata, and addon info
  - Injected into the Svelte webview before mounting

### Prompt Utilities

**`prompt_validator.py`**
- Validates Jinja2 prompt templates for syntax errors and unknown variables
- Pure module — no aqt/anki imports

**`prompt_enhancer.py`**
- LLM-based improvement of prompt templates and tweak prompts
- Uses `strip_llm_fences()` from `llm.py` to clean LLM responses

### TTS and Utilities

**`tts.py`** (PURE module — TTS API integration)
- `generate_speech(text, config)` - Dispatcher function
  - Routes to provider-specific function based on `config["tts"]["provider"]`
  - Returns: audio bytes or None
- `_call_openai_tts(...)` - OpenAI TTS API
- `_call_elevenlabs_tts(...)` - ElevenLabs API
- `_call_gemini_tts(...)` - Google Gemini TTS API
- `list_voices(provider, config)` - Returns available voices for a provider
- `cleanup_tts_temp()` - Removes stale temp audio files

**`db_helpers.py`** (PURE module — Anki Collection API wrappers)
- `get_all_models(col)` - Returns all note type (id, name) tuples
- `get_model_fields(col, model_id)` - Returns field names for a note type
- `get_current_deck_id(col)` - Returns current deck ID
- `is_review_session_finished(col)` - Checks if a review session just completed
- Provides a safe boundary between UI/settings layers and `col.*` APIs

**`hobo_mode.py`** (PURE module — fallback UI for external LLM providers)
- `is_hobo_mode_active(config)` - Returns `HoboModeState(active, reason)` if no API key is set or forced
- `get_provider_urls(prompt)` - Returns list of `ProviderURL(name, url, supports_prefill, prefilled_url)` for manual prompt pasting

**`errors.py`** (leaf module — structured error types, zero addon imports)
- `ErrorCategory` enum: `NETWORK`, `AUTH`, `RATE_LIMIT`, `API_ERROR`, `UNKNOWN`
- `AddonError` dataclass: `category`, `user_message`, `debug_detail`

**`_version.py`** (leaf module — version string, zero addon imports)
- `__version__ = "0.1.0"` — re-exported by `__init__.py` for external callers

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

Button's `pycmd('generate_story:[...]')` triggers Anki bridge with selected card IDs as JSON. `StoryWebDialog._on_bridge_cmd()` dispatches via `story_dialog_commands.handle_story_command()`.

### 7. Generate Story in Background

`story_dialog_commands` shows status message, spawns background thread that calls `generate_story()` from `story_service.py` (which extracts cards, renders prompt via Jinja2, calls LLM API), then injects response into #story-result via `webview.eval()` on main thread.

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
