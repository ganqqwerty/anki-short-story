Audit and update documentation files (`AGENTS.md`, `ARCHITECTURE.md`, `TESTING.md`, `CONFIG_SCHEMA.md`, `WEBVIEW_AND_TEMPLATES.md`, `DEVELOPMENT.md`) to match the current state of the codebase.

## What to sync

### AGENTS.md
- **Workflow helpers**: keep the Claude Code slash commands and Codex skill names aligned (`/doc-maintain` + `$doc-maintain`, `/test` + `$test`, `/add-dep` + `$add-dep`).
- **Layout table**: verify directory rows match what actually exists, including `.claude/commands/` and `.codex/skills/`.
- **Key facts**: verify Anki version, Python version, symlink path, and add-on id are still correct.
- **Pointers**: verify that pointer sections (Templates & WebView, Config Schema, Anki API source) link to files that exist and are up-to-date.
- **Testing section**: keep the command table aligned with `scripts/dev.py`, and preserve the rule that a feature is not complete until `python3 scripts/dev.py test-e2e` passes.
- **GitNexus section**: keep the repo stats, resources, and repo-local Claude Code GitNexus skill paths current.

### CONFIG_SCHEMA.md
- **Config Structure**: must match the top-level keys and nested structure of `addon/anki_short_story/config.json` exactly — no missing sections, no legacy keys.
- **Accessing Config**: all `config.get(...)` patterns must reflect current code usage.

### WEBVIEW_AND_TEMPLATES.md
- **Template Files**: must list all templates that actually exist in `addon/anki_short_story/templates/`.
- **Story Generator Architecture**: must match current entry points and dialog class names.

### ARCHITECTURE.md
- **Module Responsibilities**: every module documented in the repo structure should have an entry here describing its public API and purpose.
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
   - Large duplicated guidance blocks reappearing in `CLAUDE.md` instead of pointing to `AGENTS.md`
