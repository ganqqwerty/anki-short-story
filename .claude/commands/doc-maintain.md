Audit and update documentation files (CLAUDE.md, ARCHITECTURE.md, TESTING.md, CONFIG_SCHEMA.md, WEBVIEW_AND_TEMPLATES.md) to match the current state of the codebase.

## What to sync

### CLAUDE.md
- **Layout — addon files**: every `.py` file in `addon/anki_short_story/` must be listed with a short description. Read the actual directory to get the truth.
- **Layout — `settings/` package**: every `.py` file in `addon/anki_short_story/settings/` (excluding `auto_mapping/`) must be listed.
- **Layout — `tests/test_architecture/`**: list only test files that actually exist; update the rule count (e.g. "14 active rules: 1, 4–7, 9–14").
- **Pointers**: verify that pointer sections (Templates & WebView, Config Schema, Anki API source, GitNexus MCP) link to files that exist and are up-to-date.

### CONFIG_SCHEMA.md
- **Config Structure**: must match the top-level keys and nested structure of `addon/anki_short_story/config.json` exactly — no missing sections, no legacy keys.
- **Accessing Config**: all `config.get(...)` patterns must reflect current code usage.

### WEBVIEW_AND_TEMPLATES.md
- **Template Files**: must list all templates that actually exist in `addon/anki_short_story/templates/`.
- **Story Generator Architecture**: must match current entry points and dialog class names.

### ARCHITECTURE.md
- **Module Responsibilities**: every module listed in CLAUDE.md Layout must have an entry here describing its public API and purpose.
- **Config Structure**: same sync requirement as CONFIG_SCHEMA.md.
- **Hooks Used**: list every hook registered in `__init__.py` with its handler and purpose.
- **Import-linter contracts table**: contract names must match `pyproject.toml` `[tool.importlinter]` exactly (`grep name =` to verify).
- **Layer classification table**: every module must appear in the correct layer row, matching `tests/test_architecture/conftest.py` layer sets.
- **AST rules table**: list only active rules (files that actually exist in `tests/test_architecture/`); note removed rules.
- **Svelte build paths**: `settings_ui/` and `settings_bundle.{js,css}` — not any prior names.
- **Future Enhancements**: remove items that are already implemented.

### TESTING.md
- **What's tested table**: update module names and function names to current code.
- **Test files list**: every `.py` file in `tests/` must be listed (except `conftest.py`).
- **Architecture rules table**: list only active rules with correct descriptions.
- **Import-linter contracts table**: same contract names as `pyproject.toml`.
- **Svelte UI tests section**: directory (`settings_ui/`), build command, bundle filenames, and test file table must match actual files in `settings_ui/tests/`.

### DEVELOPMENT.md
- **Two-Python paths**: verify Anki Python path matches what `scripts/dev.py` `_candidate_paths()` discovers on each platform.
- **DEV_DEPS sync**: `DEV_DEPS` in `scripts/dev.py` must match `[dependency-groups] dev` in `pyproject.toml`.
- **Vendored packages**: listed packages must match actual directories in `addon/anki_short_story/vendor/`.
- **Svelte deps**: verify package names match `settings_ui/package.json`.

## Steps

1. **Inventory the codebase** — collect ground truth:
   - `addon/anki_short_story/*.py` and `settings/*.py` (actual files)
   - `tests/*.py` (actual test files)
   - `tests/test_architecture/*.py` (actual rule files)
   - `settings_ui/tests/**/*.ts` (actual Svelte test files)
   - Top-level keys and nested structure of `config.json`
   - Contract names from `pyproject.toml` (`[tool.importlinter]`)
   - Layer sets from `tests/test_architecture/conftest.py`

2. **Diff against docs** — for each doc section above, identify what is stale, missing, or wrong.

3. **Update the docs** — apply targeted edits. Do not rewrite sections that are already correct.

4. **Tool config sync** — verify these stay aligned:
   - `vulture_whitelist.py` must list all hook callbacks and fixtures flagged by vulture
   - `pyproject.toml [tool.bandit] skips` must match assertion patterns in code
   - `DEV_DEPS` in `scripts/dev.py` must match `[dependency-groups] dev` in `pyproject.toml`

5. **Verify** — after editing, grep each doc for known stale patterns:
   - `bridge_handler` (renamed to `story_dialog_commands`)
   - `prompt_tab_ui`, `prompt_tab_bundle` (replaced by `settings_ui`, `settings_bundle`)
   - Deleted tab module names: `ai_tab`, `fields_tab`, `params_tab`, `tweaks_tab`, `tts_tab`, `fields_autodetect`, `autodetect_dialog`
   - `"period"` as a config key (legacy, replaced by `days_back`)
   - Old contract names: `pure-and-bridge-no-upper-layers`, `bridge-py-no-sibling-tabs`
   - `setModal(True)` / "Dialog is modal" claims (dialog uses `setModal(False)`)
