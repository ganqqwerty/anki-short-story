# Architecture

This document describes the current runtime flow, module boundaries, and testing-oriented architecture of the add-on as it exists in `addon/anki_short_story/`, plus the separate hosted backend workspace in `backend/`.

## Overview

Anki loads the add-on directly from Python source. The UI is split into two Svelte 5 bundles:

- `settings_ui/` builds `addon/anki_short_story/templates/settings/settings_bundle.{js,css}`
- `story_ui/` builds `addon/anki_short_story/templates/story_svelte/story_bundle.{js,css}`

The high-level flow is:

1. Anki loads `addon/anki_short_story/__init__.py`
2. Hooks, menus, file logging, and cleanup callbacks are registered
3. UI entry points open `StoryWebDialog` or `SettingsDialog`
4. The dialogs inline a compiled Svelte bundle plus `window.__INITIAL_STATE__`
5. Svelte sends bridge commands with `pycmd(...)`
6. Python dispatchers call pure services and route results back into the webview

When we make UI, we use Svelte, we avoid using Qt widgets unless it's nessesary.

## Repository Surfaces

The repository now has two runtime surfaces that are deployed independently:

- the Anki add-on in `addon/anki_short_story/`
- the hosted backend in `backend/`

The add-on remains the source of truth for card selection, prompt assembly, tweak flows, annotated-mode orchestration, and TTS. The backend owns hosted authentication, billing state, credit checks, and managed forwarding for curated OpenAI and Gemini models.

For v1 of the managed backend integration:

- the add-on still assembles prompts locally
- `BYOK` remains a direct add-on path and does not consume backend credits
- the backend is intentionally app-scoped and does not expose a generic public OpenAI-compatible proxy

## Runtime Entry Points

the main entry point is `__init__.py` that wires together the add-on surface

## Module Responsibilities

### Entry point

- `__init__.py`: vendor-path setup, optional `debugpy`, hook wiring, menu setup, logging, and temp-file cleanup

### UI layer

We integrate buttons Generate Short story in the following places in anki ui: 
- `congrats_page.py`: overview button and optional auto-open after review completion
- `reviewer_menu.py`: reviewer context-menu entry
- `deck_browser_menu.py`: deck-browser context-menu entry

Main entry points for story generator: 
- `story_dialog.py`: non-modal singleton dialog that hosts the story Svelte bundle
- `story_dialog_commands.py`: bridge dispatcher for story actions

### Settings shell and infrastructure

- `settings/__init__.py`: modal settings dialog shell with `AnkiWebView`
- `settings/initial_state.py`: serializes config, note types, provider metadata, and paths for the settings UI
- `settings/commands.py`: bridge dispatcher for save, prompt preview/validation, async ops, and logging
- `settings/auto_mapping/*`: pure note-type field auto-mapping logic

### Pure services and adapters

- `story_service.py`: service boundary for story generation, prompt assembly, tweak flow, token-budget checks, and API connectivity tests
- `card_strategies.py`: SQL- and FSRS-based card selection
- `problematic_cards.py`: extracts mapped fields from notes/cards
- `db_helpers.py`: all `col.*` access wrappers
- `llm.py`: provider transport layer using stdlib HTTP
- `model_defaults.py`: direct provider defaults shared by transports and settings, plus alternative models for the settings dialog
- `tts.py`: TTS providers and temp-file handling
- `hobo_mode.py`: external-provider link generation and Hobo Mode detection

### Hosted backend workspace

`backend/` is a standalone Next.js + TypeScript app with these responsibilities:

- `src/auth.ts`: Auth.js configuration for browser sign-in
- `src/lib/db/*`: PostgreSQL schema and DB access
- `src/lib/auth/*`: device-link flow, backend access tokens, refresh-session lifecycle
- `src/lib/schematic/*`: Schematic customer sync, entitlement lookup, billing portal helpers, and usage metering
- `src/lib/managed/*`: curated model catalog, provider adapters, credit accounting, and managed chat orchestration
- `src/app/api/*`: add-on-facing API routes for device sign-in, account status, managed model catalog, connection testing, token refresh, and managed chat
- `src/app/{login,account,billing,link-device}`: minimal hosted web UI for login, billing, and device approval

### Prompt pipeline

- `prompt_pipeline/core.py`: shared prompt assembly
- `prompt_pipeline/normal_mode.py`: normal-mode prompt plugin
- `prompt_pipeline/annotated_mode.py`: annotated-mode suffix, structured-output config, retry budget, response parsing entry
- `annotated_schema.py`, `annotated_validation.py`, `annotated_parsing.py`, `card_linker.py`: annotated structured-output validation and post-processing

## Story Flow

### Opening the dialog

The story dialog can be opened from the overview button, the reviewer menu, the deck browser menu, or the Tools submenu. All of them call `StoryWebDialog.open_if_cards(...)`.

`StoryWebDialog.open_if_cards(...)`:

- reads config
- fetches cards with `story_service.get_cards_for_story_with_strategy(...)`
- closes any existing story dialog instance
- creates a new non-modal `QDialog`
- loads HTML from `_render_story_html(...)`

### Building the initial state

`story_initial_state.build_story_initial_state(...)` prepares the payload consumed by `story_ui/src/App.svelte`:

- selected cards
- story-dialog config subset
- Hobo Mode state
- tweaks
- FSRS enabled flag
- unmapped note-type warnings
- dark-mode flag
- add-on version

The story UI branches into:

- `NormalMode` for in-app generation and tweaking
- `HoboMode` when no API key is configured or `always_show_hobo_mode` is enabled

### Generating a story

The normal generate path is:

1. `story_ui` sends `async_cmd:{"op":"generate_story",...}`
2. `story_dialog_commands._handle_async_cmd(...)` spawns a background thread
3. `_op_generate_story(...)` optionally refetches explicit card IDs, then calls `story_service.generate_story(...)`
4. `story_service.generate_story(...)` validates config, prepares cards, assembles the prompt, checks prompt length, and calls `llm.call_llm_v2(...)`
5. In annotated mode, `prompt_pipeline.annotated_mode` attaches a JSON schema, may raise the completion budget, retries once on truncation, validates the structured response, and resolves card links
6. The dispatcher returns progress and final payloads through `window.onAsyncProgress(...)` and `window.onAsyncDone(...)`

### Tweak, refresh, browser, and TTS actions

`story_dialog_commands.py` also owns:

- `refresh_cards`
- `tweak_story`
- `regenerate_hobo_prompt`
- `tts_play`
- `tts_download:<file_path>`
- `open_browser:<card_id>`
- `toggle_view_mode`
- `open_settings`

`toggle_view_mode` persists `card_view_mode` back to config so the story UI and future launches stay in sync.

## Settings Flow

`SettingsDialog` is a modal `QDialog` shell that embeds the settings bundle. It is intentionally thin:

- it builds HTML via `_render_settings_html(...)`
- injects `window.__INITIAL_STATE__`
- routes all bridge commands to `handle_settings_command(...)`

The settings UI currently exposes tabs for various settings.

Settings are not passive, they use LLM APIs
- `test_api`
- `fetch_voices`
- `test_voice`
- `auto_map_field` - this one automatically maps the arbitrary fields to the pre-defined fields we're dealing with
- `suggest_tweak` 
- `open_log_folder`

The Prompt tab uses a pull model:

- live preview and validation go through `prompt_validate:` and `prompt_preview:`
- the real persisted save still happens through `settings_save:`

## Prompt Assembly

Prompt assembly is add-on-owned and instruction-first.

Important rules:

- user templates are rendered through `prompt_pipeline.core`
- prompt templates do not directly iterate over `cards`
- the XML card block is assembled by `prompt_pipeline/xml_cards.py`
- prompt variables are selected in `prompt_pipeline.core`
- annotated-mode requirements are appended by `prompt_pipeline.annotated_mode`
- Hobo Mode callers must ask `story_service` for a compiled prompt instead of rebuilding prompt context themselves

The hosted backend does not rebuild prompt context in v1. It accepts already-assembled chat messages from the add-on, applies curated model routing plus credit enforcement, forwards the request to the upstream provider, and meters the resulting usage.

## Configuration

The canonical config files are:

- defaults: `addon/anki_short_story/config.json`
- machine-readable schema: `addon/anki_short_story/config.schema.json`

Notable behavior:

- the persisted config matches `config.json` directly; there is no runtime migration layer
- annotated mode requires both language fields and a structured-output-capable provider
- `tooltip_trigger` is only meaningful in annotated mode
- Hobo Mode is derived at runtime from missing API keys or `always_show_hobo_mode`

## Logging

Logging is split into two layers:

- console logging: level toggled by `debug_logging`
- file logging: always DEBUG level, written to `addons21/<addon_id>/anki_short_story.log`

Both settings and story UIs can send frontend logs through `frontend_log:...`, which `settings/commands.py` and `story_dialog_commands.py` map into Python logging.

## Dependency Model

Runtime dependencies stay deliberately small:

- stdlib networking via `urllib`
- vendored `jinja2` and `markupsafe`
- no runtime Node.js requirement for users because compiled bundles are committed

The hosted backend has its own Node.js dependency tree under `backend/`. Those dependencies are for the hosted web app only and are not required for the local Anki runtime.

## Architectural Boundaries

### Import-linter contracts

`pyproject.toml` has import linter to ensure we don't ruin module boundaries 

### AST architecture tests

`tests/test_architecture/` enforces architecture rules. Changinging these rules requires justification. 
## Testing Strategy

The repository uses three complementary layers:

- Python unit/service tests in `tests/`
- Svelte/Vitest suites in `settings_ui/tests/` and `story_ui/tests/`
- backend unit/integration tests in `backend/src/**/*.test.ts`
- full-stack Anki E2E tests in `e2e/`

`python3 scripts/dev.py check` runs linting, typing, security, dead-code, dependency, architecture, Python tests, and Svelte tests for the Anki add-on workspace. It does not run e2e; `python3 scripts/dev.py test-e2e` is the completion gate for add-on features. The hosted backend is verified separately with `cd backend && npm run check` and `cd backend && npm run build`.

## Development Workflow

- edit Python under `addon/anki_short_story/`
- rebuild Svelte bundles after frontend changes with `python3 scripts/dev.py build`
- run backend checks from `backend/` when changing the hosted workspace
- restart Anki
- run the relevant test suites
- update docs when modules, config, hooks, or architecture boundaries change
