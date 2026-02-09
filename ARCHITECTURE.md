# Architecture

This document describes the architectural decisions, module organization, and technical implementation details of the Anki Short Story add-on.

## Overview

Anki Short Story is built as a pure Python add-on that integrates with Anki's hook system and congrats page. It uses Jinja2 templates for both LLM prompts and HTML generation, vendored dependencies for portability, and pure functions for testability.

**Core workflow**: Select cards by strategy → Extract field data → Render HTML template → Inject into congrats page → Generate story via LLM API on user request.

## Architectural Decisions

### 1. No Build Step

**Decision**: Anki loads Python add-ons directly from source.

**Why**: Anki's add-on system imports `__init__.py` directly at runtime. No compilation or bundling is needed.

**Benefits**:
- Fast iteration - edit and restart Anki to see changes
- No build tools required
- Simple deployment (just copy Python files)

**Trade-offs**:
- Can't use TypeScript or other compiled languages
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

**Decision**: Settings organized into 4 tabs instead of single page.

**Structure**:
1. **Fields for the stories** - Note type field mappings (with auto-detect)
2. **AI services** - API key, model, prompt template
3. **Story generation params** - Card limit, days back
4. **Tweaks** - Configurable tweak buttons for story refinement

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
  congrats/              — page-level templates
    problematic_cards.html
    instruction_message.html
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

**Implementation**: `congrats_page.py` spawns `threading.Thread` for `call_llm()`.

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

**Implementation**: Button uses `pycmd('generate_story')`, handler wraps `overview._linkHandler` in `congrats_page.py`, which handles story generation directly.

**Benefits**:
- Clean integration with Anki's modern UI
- No complex IPC mechanism needed
- Standard Anki pattern (used by many add-ons)

**Trade-offs**:
- Must wrap `_linkHandler` to intercept specific commands
- Bridge is one-way (JS → Python); updates require `web.eval()`

### 8. DOM Injection with Polling

**Decision**: Poll for `#congrats` element before injecting HTML.

**Why**: Congrats page is a SvelteKit app that loads asynchronously. The DOM may not be ready when the hook fires.

**Implementation**: See `inject_into_congrats()` in `congrats_page.py`. Polls every 50ms for up to 5 seconds, injects when found.

**Benefits**:
- Reliable injection even with async page load
- Graceful fallback (gives up after 5 seconds)
- No race conditions

**Trade-offs**:
- Slightly delayed injection (up to 5 seconds worst case)
- Polling adds small overhead (mitigated by 100ms interval)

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
- `render_prompt(card_data, template_str)` - Renders Jinja2 prompt templates from user config
  - Takes card data and template string
  - Returns rendered prompt or None if template invalid

### UI

**`congrats_page.py`**
- `build_html(col, config, deck_id)` - Builds HTML for congrats page
  - Routes through `story_service.get_cards_for_story_with_strategy()` for card data
  - Uses `card_strategies.has_cards_by_strategy()` for lightweight existence check
  - Returns: HTML string or None (if no cards)
  - Shows instruction message if cards exist but note types not mapped
- `on_overview_did_refresh(overview)` - Hook callback when congrats page loads
  - Gets current deck ID
  - Builds HTML via `build_html()`
  - Injects into congrats page
  - Sets up bridge handler
- `inject_into_congrats(overview, html)` - DOM injection with polling
  - Polls for `.congrats` element (up to 5 seconds)
  - Injects HTML via `web.eval()`
- `_setup_bridge_handler(overview)` - Wraps `overview._linkHandler`
  - Intercepts bridge commands via `bridge_handler.dispatch_bridge_command()`

**`reviewer_menu.py`**
- `_render_story_generator(cards, tweaks)` - Renders standalone story generator HTML document
  - Wraps `story_generator.html` template in full HTML document for `AnkiWebView`
- `StoryWebDialog` - Modal dialog for story generation during review
  - Uses `AnkiWebView` with `_render_story_generator()`
  - Bridge command handling via `bridge_handler.dispatch_bridge_command()`
- `setup_reviewer_menu()` - Registers hook for reviewer context menu
  - Adds "Generate Short Story" to reviewer's More menu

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
- `SettingsDialog` - Main dialog with 4 tabs
  - Lazy-loaded (only when user clicks Config)
  - Tabs: Fields, AI services, Params, Tweaks
  - `accept()` method saves all tabs' config via `mw.addonManager.writeConfig()`

**`settings/fields_tab.py`**
- `create_fields_tab(config)` - Creates "Fields for the stories" tab
  - Iterates over all note types via `mw.col.models.all_names_and_ids()`
  - For each note type: QGroupBox with 3 dropdowns (Word, Definition, Sentence)
  - Returns: `(QWidget, field_rows)` where `field_rows` is used by `save_mappings()`
- `save_mappings(field_rows)` - Extracts mappings from UI widgets
  - Returns: `{model_id_str: {role: field_name}}`

**`settings/ai_tab.py`**
- `create_ai_services_tab(config)` - Creates "AI services" tab
  - API key input (password field)
  - Model input (text field)
  - Prompt template input (QPlainTextEdit)
  - Returns: `(QWidget, AIServicesWidgets)`
- `save_ai_config(widgets, existing_config)` - Extracts AI config from UI
  - Preserves `max_tokens` and `provider` from existing config
  - Returns: `{provider, api_key, model, prompt_template, max_tokens}`

**`settings/params_tab.py`**
- `create_params_tab(config)` - Creates "Story generation params" tab
  - Card limit combo box (5, 10, 15)
  - Days back input (0 = today only)
  - Returns: `(QWidget, ParamsWidgets)`
- `save_params_config(widgets)` - Extracts params from UI
  - Returns: `{limit, days_back}`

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

**`templates/congrats/problematic_cards.html`**
- Main wrapper template for congrats page
- Conditionally shows instruction message or story generator
- Includes: `instruction_message.html`, `story/story_generator.html`

**`templates/congrats/instruction_message.html`**
- Shows when problematic cards exist but note types aren't mapped
- Guides user to settings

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

### 5. Build HTML

`build_html()` prepares context with show_instruction flag and cards list, calls `render_template()`. Jinja2 conditionally includes instruction message or card list with story UI. Returns HTML string.

### 6. Inject into Congrats Page

`inject_into_congrats()` generates JavaScript that polls for #congrats element (100ms intervals, 5 second timeout), injects HTML via `insertAdjacentHTML` when found. Executes via `overview.web.eval()`.

### 7. User Clicks "Generate Story"

Button's `pycmd('generate_story:[...]')` triggers Anki bridge with selected card IDs as JSON. Wrapped handler in `congrats_page.py` intercepts, calls `_handle_generate_story(card_ids)`.

### 8. Generate Story in Background

`_handle_generate_story()` shows status message, spawns background thread that calls `generate_story()` from `story_service.py` (which extracts cards, renders prompt via Jinja2, calls LLM API), then injects response into #story-result via `web.eval()` on main thread.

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
- `overview.web.eval(js_code)` - Execute JavaScript in webview
- `overview._linkHandler(url)` - Handle pycmd() calls from JS

**Day Cutoff**
- `mw.col.sched.day_cutoff` - Timestamp when "today" started

### SvelteKit Integration

Anki 25.09+ uses SvelteKit for the congrats page. This affects how we inject HTML:

**Challenge**: SvelteKit apps load asynchronously. The DOM may not be ready when the hook fires.

**Solution**: Poll for `#congrats` element before injecting.

**Bridge Commands**: Use Anki's standard `pycmd()` mechanism. SvelteKit doesn't interfere with this.

## Config Structure

Configuration is stored via `mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__))`:

```python
{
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
- Tweaks: `config.get("tweaks", [])`
- Debug logging: `config.get("debug_logging", False)`

**Default config**: `addon/anki_short_story/config.json` (not yet created, using runtime defaults)

## Testing Strategy

### What's Tested (Automated)

**`test_problematic_cards.py`**
- `strip_html()` - HTML stripping correctness
- `build_html()` - HTML generation
  - None when no cards
  - Contains word fields
  - Again count displayed
  - HTML stripped from card fields
  - Deleted cards skipped
  - Instruction message when note types not mapped
  - Empty field placeholder
  - Config/field-mapping logic (unconfigured MID, partial mappings, stale mappings)
  - Interactive UI elements (card data JSON, word tags, generate button)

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
- Bridge command wrapping
- **Why not tested**: Requires Anki running
- **Manual verification**: Finish review, check congrats page

**DOM Injection**
- Polling for `#congrats` element
- `web.eval()` execution
- **Why not tested**: Requires browser/webview
- **Manual verification**: Check HTML appears on congrats page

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
- **Card selection** (`card_strategies.py`) separated from **field extraction** (`problematic_cards.py`), **service orchestration** (`story_service.py`), and **UI** (`congrats_page.py`, `reviewer_menu.py`)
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

Module layering is enforced by `tests/test_architecture/`, which parses source files with Python's `ast` module and verifies import rules at the AST level. This catches violations that linters can't (e.g., distinguishing module-level imports from function-level lazy imports).

**Layer classification** (defined in `tests/test_architecture/conftest.py`):

| Layer | Modules | May import aqt/anki at module level? |
|-------|---------|--------------------------------------|
| Pure logic | `llm`, `prompt`, `templates`, `story_service`, `problematic_cards`, `card_strategies`, `settings.auto_mapping`, `prompt_validator`, `prompt_enhancer`, `tts` | No |
| Bridge | `bridge_handler` | No (lazy imports in functions OK) |
| UI | `congrats_page`, `reviewer_menu` | Yes |
| Settings | `settings` | Yes |
| Settings tabs | `settings.ai_tab`, `settings.fields_tab`, `settings.fields_autodetect`, `settings.autodetect_dialog`, `settings.params_tab`, `settings.tweaks_tab` | Yes |
| Entry point | `__init__` | Yes |

Additional deep rules (check ALL imports including lazy/function-level):
- **Rule 6**: UI + bridge + settings tabs must not import core logic (`llm`, `prompt`) — forces business logic through `story_service` or `settings.auto_mapping`
- **Rule 7**: Settings tabs must not import UI modules — prevents coupling between settings and UI
- **Rule 8**: Pure modules must not import bridge modules — keeps data/logic layer independent of command routing

Run with `$UV run pytest tests/test_architecture/ -v`. When adding a new module, classify it into a layer set in `tests/test_architecture/conftest.py` — the completeness test will fail until you do.

## References

- **Anki API**: `~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages/`
  - `aqt/gui_hooks.py` - Hook signatures
  - `aqt/main.py` - AnkiQt (mw) API
  - `anki/collection.py` - Collection API
- **Jinja2 Docs**: https://jinja.palletsprojects.com/
- **OpenAI API**: https://platform.openai.com/docs/api-reference
