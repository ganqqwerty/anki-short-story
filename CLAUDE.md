# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Anki desktop add-on. Add-ons are written in Python and live in `addon/`. Each subdirectory under `addon/` is one add-on. Remote: https://github.com/ganqqwerty/anki-short-story.git

## Documentation Maintenance

After any major refactoring — adding/removing/renaming modules, changing config schema, adding hooks, changing layer architecture, or completing a migration phase — run `/doc-maintain` to audit and update `CLAUDE.md`, `ARCHITECTURE.md`, and `TESTING.md`. The skill contains the full checklist of what to sync and how to verify.

## Module Structure Index

[`module_structure.xml`](module_structure.xml) is the canonical index of all 27 addon modules. It contains every module's layer, description, imports (with reasons), and all 43 dependency edges. **Consult this file first** when you need to understand the module graph, find where something is imported, or check architectural layering.

## Layout

| Directory | Contents |
|-----------|----------|
| `addon/anki_short_story/` | The add-on package (Python source) |
| `addon/anki_short_story/settings/` | Settings dialog package (QDialog shell + Svelte bridge) |
| `addon/anki_short_story/settings/auto_mapping/` | LLM-based automatic field mapping |
| `addon/anki_short_story/templates/` | Jinja2 HTML templates (story UI, components) |
| `addon/anki_short_story/vendor/` | Bundled dependencies (Jinja2, MarkupSafe) |
| `tests/` | Unit + architecture tests |
| `tests/test_architecture/` | Architecture boundary enforcement (14 active rules) |
| `e2e/` | End-to-end tests (real Qt widgets, real Anki runtime) |
| `scripts/` | `dev.py` (task runner), `release.py` (build .ankiaddon) |
| `settings_ui/` | Svelte 5 + TypeScript source for settings UI |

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
        "max_tokens": 1000,
        "max_prompt_tokens": 20000  # max estimated tokens for prompts sent to LLM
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

Use `python3 scripts/dev.py check` for the full QC suite, or `/test` for the Claude Code
skill version. See `TESTING.md` for details.

`scripts/dev.py` auto-discovers Anki's Python. Override via `.env` file if needed.

| Task | Command |
|------|---------|
| Full QC | `python3 scripts/dev.py check` |
| Unit tests | `python3 scripts/dev.py test` |
| Linter | `python3 scripts/dev.py lint` |
| Type checker | `python3 scripts/dev.py typecheck` |
| Architecture | `python3 scripts/dev.py arch` |
| Dead code | `python3 scripts/dev.py deadcode` |
| Security | `python3 scripts/dev.py security` |
| Dependencies | `python3 scripts/dev.py deps` |
| Coverage | `python3 scripts/dev.py coverage` |
| SonarQube | `python3 scripts/dev.py sonar` |
| Mutation test | `python3 scripts/dev.py muttest` |
| XML inventory | `python3 scripts/dev.py xml-inventory` |
| XML validate | `python3 scripts/dev.py xml-validate` |

To discover the raw Anki Python path (for one-off commands not covered by dev.py):

```bash
python3 scripts/dev.py info
```

**Available skills**: `/test` (full QC suite + coverage), `/doc-maintain` (audit docs after refactoring), `/sync-xml` (sync module_structure.xml with codebase).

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
