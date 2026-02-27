# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Anki desktop add-on. Add-ons are written in Python and live in `addon/`. Each subdirectory under `addon/` is one add-on. Remote: https://github.com/ganqqwerty/anki-short-story.git

## Documentation Maintenance

After any major refactoring — adding/removing/renaming modules, changing config schema, adding hooks, changing layer architecture, or completing a migration phase — run `/doc-maintain` to audit and update `CLAUDE.md`, `ARCHITECTURE.md`, and `TESTING.md`. The skill contains the full checklist of what to sync and how to verify.

## Layout

```
addon/
  anki_short_story/              — the add-on package
    __init__.py                  — entry point, hook registration, menu setup
    problematic_cards.py         — SQL queries, card data extraction (pure data)
    llm.py                       — LLM API integration, strip_llm_fences utility
    prompt.py                    — Jinja2 prompt template rendering
    prompt_validator.py          — prompt template syntax/variable validation
    prompt_enhancer.py           — LLM-based prompt and tweak improvement
    templates.py                 — generic HTML template rendering utilities
    story_dialog_commands.py     — story dialog pycmd() command dispatcher (UI layer)
    congrats_page.py             — congrats page hook (opens StoryWebDialog on session end)
    story_service.py             — pure story generation logic (no UI)
    story_dialog.py              — StoryWebDialog (non-modal dialog with open_if_cards)
    reviewer_menu.py             — reviewer More menu entry (delegates to story_dialog)
    deck_browser_menu.py         — deck browser context menu (Generate Short Story entry)
    config_migration.py          — config deep-merge and versioned schema migration
    card_strategies.py           — card selection strategies (SQL: most_fails; FSRS: hardest, fragile, forgotten)
    tts.py                       — text-to-speech API integration (OpenAI, ElevenLabs, Gemini)
    db_helpers.py                — Anki Collection API wrappers for UI/settings layers
    hobo_mode.py                 — fallback UI for external LLM providers without API keys
    errors.py                    — structured error types (leaf module, no addon imports)
    _version.py                  — add-on version string (leaf module, no addon imports)
    settings/                    — settings dialog package
      __init__.py                — SettingsDialog (pure QDialog + AnkiWebView Svelte shell)
      commands.py                — settings pycmd() command dispatcher (SETTINGS_TAB layer)
      initial_state.py           — builds window.__INITIAL_STATE__ JSON for the Svelte UI
      auto_mapping/              — LLM-based automatic field mapping
        __init__.py              — public API (auto_map_note_type, auto_map_all_note_types)
        mapper.py                — mapping orchestration logic
        parser.py                — LLM response parsing and validation
        prompt.py                — prompt construction for field detection
        sampler.py               — sample card fetching
        types.py                 — FieldMapping, AutoMappingResult types
    templates/
      story/                     — reusable story generator
        story_generator.html     — complete UI (tags, button, result, JS)
      components/                — reusable UI components
        card_tag.html            — interactive word tag (clickable, removable)
    vendor/                      — bundled dependencies
      jinja2/                    — template engine
      markupsafe/                — Jinja2 dependency
tests/
  conftest.py                    — mocks aqt/anki so tests run outside Anki
  test_problematic_cards.py      — tests for strip_html and field extraction utilities
  test_prompt.py                 — tests for Jinja2 prompt rendering
  test_story_service.py          — tests for story generation logic
  test_story_dialog_commands.py  — tests for story dialog pycmd() dispatcher
  test_settings_commands.py      — tests for settings pycmd() dispatcher
  test_story_dialog_rendering.py — tests for story dialog HTML rendering
  test_prompt_enhancer.py        — tests for LLM-based prompt enhancement
  test_prompt_validator.py       — tests for prompt template validation
  test_prompt_tab.py             — tests for prompt bridge handlers in settings/commands.py
  test_auto_mapping_mapper.py    — tests for auto-mapping orchestration
  test_auto_mapping_parser.py    — tests for LLM response parsing
  test_auto_mapping_prompt.py    — tests for auto-mapping prompt construction
  test_auto_mapping_sampler.py   — tests for sample card fetching
  test_config_migration.py       — tests for config migration
  test_card_strategies.py        — tests for card selection strategies
  test_llm.py                    — tests for LLM API integration (provider dispatch, HTTP parsing)
  test_templates.py              — tests for HTML template rendering
  test_tts.py                    — tests for TTS API integration (3 providers)
  test_hobo_mode.py              — tests for Hobo Mode detection and URL generation
  test_db_helpers.py             — living API contract for all col.* methods used by the add-on
  test_errors.py                 — tests for structured error types
  test_settings_defaults.py      — tests for settings default values
  test_settings_respected.py     — tests for settings being respected in logic
  test_settings_bridge_ops.py    — tests for settings bridge command operations
  test_settings_orphans.py       — tests for orphaned settings detection
  test_reset_defaults.py         — tests for resetting config to defaults
  test_integration_story_generation.py — integration tests against real anki.Collection
  test_architecture/             — architecture boundary enforcement (14 active rules: 1, 4–7, 9–14)
    conftest.py                  — layer defs, AST helpers, shared functions
    test_rule1_no_anki_at_module_level.py
    test_rule4_no_circular_deps.py
    test_rule5_all_modules_classified.py
    test_rule6_no_direct_core_logic.py
    test_rule7_settings_no_ui_imports.py
    test_rule9_settings_coverage.py
    test_rule10_db_access_restricted.py
    test_rule11_settings_shell_only.py
    test_rule12_deleted_tab_files.py
    test_rule13_settings_commands_pure_only.py
    test_rule14_leaf_modules.py
e2e/
  __init__.py                    — empty package marker
  conftest.py                    — Anki session setup (anki_base, anki_app, anki_mw, collection_with_cards fixtures)
  test_story_dialog.py           — StoryWebDialog e2e tests (real Qt widgets, QTest clicks)
  test_settings_dialog.py        — SettingsDialog e2e tests (real QDialog, build_initial_state)
  test_settings_navigation.py    — Settings tab navigation + Test API button e2e tests
scripts/
  release.py                     — build validated .ankiaddon packages
pyproject.toml                   — pytest config, ruff (bug-only linter) config
README.md                        — user-facing documentation
ARCHITECTURE.md                  — architectural decisions and module design
DEBUGGING.md                     — how to connect the add-on to Anki, how to debug
TESTING.md                       — how to run tests and linter
```

## Key facts

- Anki desktop add-ons are **Python**, not Java. The IntelliJ `.idea/` config is a leftover from project init.
- Anki on this machine is version **25.09** (uv-based launcher) and uses **Python 3.13.5**.
- Add-ons directory: `~/Library/Application Support/Anki2/addons21/`
- Each add-on is symlinked from `addons21/<numeric-id>` into `addon/<name>/` in this repo. The symlink for `anki_short_story` already exists at id `1000000001`.
- To re-symlink (e.g. after cloning fresh):
  ```bash
  ln -sf /Users/iuriikatkov/IdeaProjects/anki-short-story/addon/anki_short_story \
         "$HOME/Library/Application Support/Anki2/addons21/1000000001"
  ```
- **No build step.** Anki loads `__init__.py` directly. Edit the file, restart Anki, done.

## Template System

The add-on uses **Jinja2** (bundled with Anki 25.09) for two purposes:

### 1. LLM Prompt Rendering (`prompt.py`)

Renders prompts using Jinja2 template strings from config (user-editable in settings). Templates access `cards` variable with word/definition/sentence/again_count fields. Returns rendered prompt or None if invalid.

### 2. HTML Generation (`templates.py`)

Renders HTML for the story dialog from template files:
- Templates located in `addon/anki_short_story/templates/`
- Organized by purpose:
  - `templates/story/` — story generator UI
  - `templates/components/` — reusable UI elements
- Jinja2 environment with autoescape enabled (prevents XSS)
- Template loading cached (no file I/O after first render)

**Template Files**:
- `story/story_generator.html` - Complete story UI (word tags, generate button, result area, all JS)
- `components/card_tag.html` - Interactive word tag (clickable to open Browser, X to remove)

**Story Generator Architecture**:
The `story_generator.html` template is a self-contained UI component rendered by `story_dialog.py` into a `StoryWebDialog` (non-modal `QDialog` with `AnkiWebView`). The dialog fetches its own cards via `StoryWebDialog.open_if_cards(parent, deck_id)` and is opened from both:
- **Congrats page** (automatically via `congrats_page.py` when review session ends)
- **Reviewer menu** (manually via "Generate Short Story" in the More menu)

Both places are one-liner calls to `StoryWebDialog.open_if_cards()`.

## JavaScript in Anki WebView (CRITICAL)

When injecting JavaScript into Anki's webview, there are important gotchas:

### 1. Scripts in innerHTML don't execute

When you inject HTML via `element.innerHTML = ...`, any `<script>` tags are **NOT executed**. This is a browser security feature.

**Wrong approach** (scripts won't run):
```python
overview.mw.web.eval(f"""
    div.innerHTML = {json.dumps(html_with_script_tags)};
""")
```

**Correct approach** - inject JavaScript directly via `web.eval()`:
```python
overview.mw.web.eval(f"""
    div.innerHTML = {json.dumps(html)};
    // JavaScript code here runs immediately
    {javascript_code}
""")
```

### 2. Functions must be on `window` for onclick handlers

Functions defined inside an IIFE (immediately invoked function expression) are not globally accessible. HTML `onclick` handlers need global functions.

**Wrong approach** (functions not accessible):
```python
_JS = """
(function() {
    function myHandler() { ... }  // NOT global!
})();
"""
```

**Correct approach** - attach to `window`:
```python
_JS = """
window.myHandler = function() { ... };  // Globally accessible
"""
```

### 3. JSON in templates needs `|safe` filter

Jinja2's autoescape converts `"` to `&#34;`, breaking JSON parsing.

**Wrong** (JSON gets escaped):
```html
<script type="application/json" id="data">{{ my_json }}</script>
```

**Correct** - use `|safe` filter:
```html
<script type="application/json" id="data">{{ my_json|safe }}</script>
```

The JSON is already safely escaped by Python's `json.dumps()`, so `|safe` is appropriate here.

### 4. Current JavaScript location

Interactive JavaScript is defined in `templates/story/story_generator.html` as inline `<script>` tags. The `StoryWebDialog` loads templates via `AnkiWebView.setHtml()`, which executes scripts normally.

## Config Structure

Configuration is stored via `mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__))` and has four main sections:

```python
{
    "_config_version": 1,         # config schema version (managed by config_migration.py)
    "mappings": {
        "<model_id>": {           # str(note_type_id)
            "target_word": "field_name",
            "definition": "field_name",
            "target_sentence": "field_name"
        },
        # ... one entry per configured note type
    },
    "llm": {
        "provider": "openai",     # or "anthropic", "gemini"
        "api_key": "sk-...",
        "model": "gpt-4o-mini",
        "prompt_template": "...", # Jinja2 template string
        "max_tokens": 1000
    },
    "card_selection": {
        "limit": 10,                   # number of words to include in story
        "days_back": 0,                # 0 = today only, 1 = today + yesterday, etc.
        "strategy": "most_fails",      # most_fails, most_fails_hards, hardest, fragile, forgotten
        "suspended": "exclude",        # exclude, include, only
        "randomize_order": false       # shuffle card order before truncating to limit
    },
    "tts": {
        "provider": "",                # openai, elevenlabs, gemini, or "" to disable
        "openai": {
            "api_key": "",
            "voice": "alloy",
            "model": "gpt-4o-mini-tts"
        },
        "elevenlabs": {
            "api_key": "",
            "voice_id": "",
            "voice_name": ""
        },
        "gemini": {
            "api_key": "",
            "voice": "Kore",
            "model": "gemini-2.5-flash-preview-tts"
        }
    },
    "prompt_variables": [            # user-defined variables for the prompt template
        {"name": "Story_Genre", "values": ["short story", "mystery story"]},
        # On each generation, one value per variable is chosen randomly
        # and injected into the Jinja2 template context (e.g. {{ Story_Genre }})
    ],
    "show_story_on_congrats": true,  # auto-open story dialog after review
    "always_show_hobo_mode": false,  # show Hobo Mode even when API key is set
    "clickable_words_in_story": true, # make target words in story clickable
    "tweaks": [                      # tweak buttons shown after story generation
        {"label": "Shorter", "prompt": "Make the story shorter"},
        {"label": "Simpler", "prompt": "Use simpler vocabulary"}
    ],
    "debug_logging": false           # enable DEBUG level logging (requires restart)
}
```

**Config migration**: On startup, `config_migration.py` deep-merges `config.json` defaults into the user's saved config so new nested keys (e.g. `tts.gemini`) are picked up automatically. See `ARCHITECTURE.md` for details.

**Accessing config**:
- Field mappings: `config.get("mappings", {})`
- LLM settings: `config.get("llm", {})`
- Card selection: `config.get("card_selection", {})`
- Prompt variables: `config.get("prompt_variables", [])`
- Show story on congrats: `config.get("show_story_on_congrats", True)`
- Tweaks: `config.get("tweaks", [])`
- Debug logging: `config.get("debug_logging", False)`

**Note**: A note type only appears on the congrats page if all three fields (target_word, definition, target_sentence) are mapped. Partial or missing mappings cause that note type to be skipped.

## Running tests and linter

Two Python environments are in play — use the right one for each task:

| Task | Command |
|------|---------|
| Unit tests (`tests/`) | `"$ANKI_PYTHON" -m pytest tests/` |
| E2E tests (`e2e/`) | `"$ANKI_PYTHON" -m pytest e2e/ -v` |
| Linter | `$UV run ruff check` |
| Type checker | `$UV run mypy` |
| Architecture contracts | `PYTHONPATH=addon $UV run lint-imports` |
| Coverage | `"$ANKI_PYTHON" -m pytest tests/ --cov --cov-report=term-missing` |

```bash
export UV=/Applications/Anki.app/Contents/MacOS/uv   # uv is bundled with Anki
export ANKI_PYTHON="/Users/$USER/Library/Application Support/AnkiProgramFiles/.venv/bin/python3"
```

**Why two Pythons?**
- **`$UV run`** creates `.venv` from `pyproject.toml`. It installs `pytest-qt` (a project
  dependency) but **does not include Qt** (PyQt6 lives only in Anki's venv). Since
  `pytest-qt` requires Qt at plugin init time, `$UV run pytest` always fails with
  `"pytest-qt requires PyQt6"`. Use it only for tools that don't need Qt: `ruff`,
  `mypy`, `lint-imports`.
- **`$ANKI_PYTHON`** is Anki's bundled Python venv. It has `pytest`, `PyQt6`, `aqt`,
  and `anki` — everything needed for both unit tests and e2e tests. Use it for all
  `pytest` invocations.

See `TESTING.md` for details on what's covered and what isn't.

## Building a release

```bash
python scripts/release.py                # build .ankiaddon (runs checks first)
python scripts/release.py --skip-checks  # skip pytest/ruff/mypy
```

Output: `dist/anki-short-story-<version>.ankiaddon`. Version is read from `pyproject.toml` and must match `__init__.py.__version__`.

## Debugging

Read `DEBUGGING.md` for the full guide. Short version:

| Method | When to use |
|--------|------------|
| Anki error popup | Automatic on load crash — gives full traceback |
| `showInfo("...")` | Quick value check — shows a popup in Anki |
| `print(...)` | Launch Anki from terminal to see stdout |
| VS Code + debugpy | Full breakpoints — set `DEBUG_ANKI=1` before launch, attach in VS Code |

## Anki API source (CRITICAL — read before using any Anki API)

Anki's API changes between versions. Do **not** rely on memory or training data for hook names,
class attributes, or function signatures. Always read the actual installed source first:

```
ANKI_SRC=~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages
```

Key files to read before writing add-on code:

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

## Code Style

- **Use types wherever possible** - Function signatures, return types, local variables
- **Functions should be self-documenting** - Avoid excessive comments
- **If logic needs a comment, extract it into a named function** - Code clarity over inline comments
- **Docstrings for public APIs** - Document what functions do, their parameters, and return values
- **Pure functions preferred** - Easier to test, no hidden state or side effects
- **Configuration-driven** - Use config for user preferences, not hardcoded values

## IDE

Use **VS Code** for Python/add-on work (has Python extension + debugpy). IntelliJ on this machine does not have the Python plugin.

<!-- gitnexus:start -->
# GitNexus MCP

This project is indexed by GitNexus as **anki-short-story** (1853 symbols, 6151 relationships, 156 execution flows).

GitNexus provides a knowledge graph over this codebase — call chains, blast radius, execution flows, and semantic search.

## Always Start Here

For any task involving code understanding, debugging, impact analysis, or refactoring, you must:

1. **Read `gitnexus://repo/{name}/context`** — codebase overview + check index freshness
2. **Match your task to a skill below** and **read that skill file**
3. **Follow the skill's workflow and checklist**

> If step 1 warns the index is stale, run `npx gitnexus analyze` in the terminal first.

## Skills

| Task | Read this skill file |
|------|---------------------|
| Understand architecture / "How does X work?" | `.claude/skills/gitnexus/exploring/SKILL.md` |
| Blast radius / "What breaks if I change X?" | `.claude/skills/gitnexus/impact-analysis/SKILL.md` |
| Trace bugs / "Why is X failing?" | `.claude/skills/gitnexus/debugging/SKILL.md` |
| Rename / extract / split / refactor | `.claude/skills/gitnexus/refactoring/SKILL.md` |

## Tools Reference

| Tool | What it gives you |
|------|-------------------|
| `query` | Process-grouped code intelligence — execution flows related to a concept |
| `context` | 360-degree symbol view — categorized refs, processes it participates in |
| `impact` | Symbol blast radius — what breaks at depth 1/2/3 with confidence |
| `detect_changes` | Git-diff impact — what do your current changes affect |
| `rename` | Multi-file coordinated rename with confidence-tagged edits |
| `cypher` | Raw graph queries (read `gitnexus://repo/{name}/schema` first) |
| `list_repos` | Discover indexed repos |

## Resources Reference

Lightweight reads (~100-500 tokens) for navigation:

| Resource | Content |
|----------|---------|
| `gitnexus://repo/{name}/context` | Stats, staleness check |
| `gitnexus://repo/{name}/clusters` | All functional areas with cohesion scores |
| `gitnexus://repo/{name}/cluster/{clusterName}` | Area members |
| `gitnexus://repo/{name}/processes` | All execution flows |
| `gitnexus://repo/{name}/process/{processName}` | Step-by-step trace |
| `gitnexus://repo/{name}/schema` | Graph schema for Cypher |

## Graph Schema

**Nodes:** File, Function, Class, Interface, Method, Community, Process
**Edges (via CodeRelation.type):** CALLS, IMPORTS, EXTENDS, IMPLEMENTS, DEFINES, MEMBER_OF, STEP_IN_PROCESS

```cypher
MATCH (caller)-[:CodeRelation {type: 'CALLS'}]->(f:Function {name: "myFunc"})
RETURN caller.name, caller.filePath
```

<!-- gitnexus:end -->
