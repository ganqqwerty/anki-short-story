# Testing and linting

## Quick start

```bash
python3 scripts/dev.py check    # full QC: lint + typecheck + security + deadcode + deps + arch + test + svelte
```

Or run individual tools — `scripts/dev.py` auto-discovers Anki's Python:

```bash
python3 scripts/dev.py test          # unit + architecture tests
python3 scripts/dev.py test-e2e      # e2e tests (requires Anki runtime)
python3 scripts/dev.py lint          # ruff linter
python3 scripts/dev.py typecheck     # mypy
python3 scripts/dev.py arch          # import-linter contracts
python3 scripts/dev.py complexity    # radon
python3 scripts/dev.py deadcode      # vulture dead code detection
python3 scripts/dev.py security      # bandit security linter
python3 scripts/dev.py deps          # deptry dependency checking
python3 scripts/dev.py coverage      # tests with coverage
python3 scripts/dev.py muttest       # mutation testing (slow, opt-in)
```

If Anki isn't auto-detected, set `ANKI_PYTHON` in a `.env` file (see `.env.example`).

<details>
<summary>Raw commands (for reference / CI)</summary>

All tools run on Anki's bundled Python — it has PyQt6, aqt, anki, pytest, ruff, mypy, radon, import-linter, pytest-cov, vulture, bandit, deptry, and pytest-randomly:

```bash
export ANKI_PYTHON="/Users/$USER/Library/Application Support/AnkiProgramFiles/.venv/bin/python3"
export ANKI_BIN="/Users/$USER/Library/Application Support/AnkiProgramFiles/.venv/bin"
```

```bash
"$ANKI_PYTHON" -m pytest tests/             # unit + architecture tests
"$ANKI_PYTHON" -m pytest e2e/ -v            # e2e tests (requires Anki runtime)
"$ANKI_PYTHON" -m ruff check                # linter (pyflakes + mccabe)
"$ANKI_PYTHON" -m mypy                      # static type checking
PYTHONPATH=addon "$ANKI_BIN/lint-imports"    # declarative architecture contracts
"$ANKI_PYTHON" -m radon cc addon/anki_short_story/ --min C --ignore vendor --show-complexity  # complexity
```

</details>

---

## Tests

### What's tested

| Module / function | What's verified |
|---|---|
| **problematic_cards.py** ||
| `strip_html` | Tag removal, whitespace collapsing, edge cases |
| **prompt.py** ||
| `render_prompt` | Jinja2 template rendering, loops, conditionals, loop variables (loop.last, loop.index), invalid syntax handling |
| **story_service.py** ||
| `get_card_data_by_ids` | Card filtering for interactive word removal, None handling, empty list, order preservation, field preservation |
| `generate_story` | API key validation, card extraction, filtering, prompt rendering, LLM call, error handling |
| **story_dialog_commands.py** ||
| Bridge command parsing | generate_story: and open_browser: command formats, JSON parsing, large IDs |

### How it works

Tests live in `tests/`.  `conftest.py` injects mock modules for `aqt` and
`anki` into `sys.modules` so that the add-on package can be imported in a
normal Python process — no running Anki required.

**Test files**:
- `test_problematic_cards.py` - Tests for strip_html utility
- `test_prompt.py` - Tests for Jinja2 prompt rendering
- `test_story_service.py` - Tests for pure story generation logic (incl. build_variable_context, render_prompt_preview, get_cards_for_story_with_strategy)
- `test_story_dialog_commands.py` - Tests for story dialog pycmd dispatcher (handle_story_command)
- `test_settings_commands.py` - Tests for settings pycmd dispatcher (handle_settings_command)
- `test_story_dialog_rendering.py` - Tests for story dialog HTML rendering
- `test_prompt_enhancer.py` - Tests for LLM-based prompt enhancement
- `test_prompt_validator.py` - Tests for prompt template validation
- `test_prompt_tab.py` - Tests for prompt bridge handlers in settings/commands.py
- `test_auto_mapping_mapper.py` - Tests for auto-mapping orchestration
- `test_auto_mapping_parser.py` - Tests for LLM response parsing
- `test_auto_mapping_prompt.py` - Tests for auto-mapping prompt construction
- `test_auto_mapping_sampler.py` - Tests for sample card fetching
- `test_config_migration.py` - Tests for config migration
- `test_card_strategies.py` - Tests for card selection strategies
- `test_llm.py` - Tests for LLM API integration (provider dispatch, HTTP parsing)
- `test_templates.py` - Tests for HTML template rendering
- `test_tts.py` - Tests for text-to-speech API integration (3 providers, WAV conversion)
- `test_hobo_mode.py` - Tests for Hobo Mode detection and URL generation
- `test_db_helpers.py` - Living API contract for all col.* methods used by the add-on
- `test_errors.py` - Tests for structured error types
- `test_settings_defaults.py` - Tests for settings default values
- `test_settings_respected.py` - Tests for settings being respected in logic
- `test_settings_bridge_ops.py` - Tests for settings bridge command operations
- `test_settings_orphans.py` - Tests for orphaned settings detection
- `test_reset_defaults.py` - Tests for resetting config to defaults
- `test_integration_story_generation.py` - Integration tests against real anki.Collection (skip outside Anki uv)
- `test_architecture/` - Architecture boundary enforcement (14 active rules: 1, 4–7, 9–14)

Pure functions in `problematic_cards.py`, `prompt.py`, and `story_dialog_commands.py` are tested directly.
`__init__.py` is thin hook-wiring glue; keep it that way so that new logic is automatically
testable. UI modules (`congrats_page.py`, `reviewer_menu.py`, settings) require Anki and are verified manually.

### E2E tests (require full Anki runtime + Qt)

`e2e/` exercises the complete add-on stack: real `aqt.mw`, real `anki.Collection`,
real Qt widgets, real `AnkiWebView`, and real add-on hook registration. The Anki
application is started in-process via `aqt._run(exec=False)` — which initialises
everything without entering the Qt event loop.

**What's covered:**

| Test | What it verifies |
|------|-----------------|
| `test_open_if_cards_returns_false_*` | `open_if_cards()` gate when no mapped cards exist |
| `test_open_if_cards_returns_true_*` | Dialog opens and is visible when mapped cards exist |
| `test_dialog_is_non_modal` | `setModal(False)` confirmed on real QDialog |
| `test_dialog_html_contains_expected_ui_elements` | Template renders into AnkiWebView correctly |
| `test_close_button_hides_dialog` | `QTest.mouseClick()` on real QPushButton |
| `test_generate_story_command_calls_llm` | pycmd bridge dispatches to LLM (mocked) |
| `test_refresh_cards_command_does_not_crash` | refresh_cards pycmd survives with real mw |
| `test_settings_dialog_creates_and_shows` | SettingsDialog is a real visible QDialog |
| `test_initial_state_injected_into_webview` | HTML contains `window.__INITIAL_STATE__` |
| `test_initial_state_has_required_keys` | `build_initial_state()` JSON has required keys |
| `test_save_command_writes_config` | `settings_save` pycmd calls `writeConfig` |
| `test_all_tabs_are_reachable` | all 6 Svelte tabs clickable in real `AnkiWebView` DOM |
| `test_test_api_fires_backend` | `async_cmd test_api` bridge → background thread → `story_service` (mocked) |

**Run e2e tests**:

```bash
python3 scripts/dev.py test-e2e    # all 13 e2e tests
```

**Outside Anki's Python:** e2e tests skip automatically with `"No module named 'aqt'"`.

```bash
uv run pytest e2e/ -v   # SKIPPED: could not import 'aqt'
```

The `e2e/conftest.py` creates an isolated temp `ANKI_BASE` directory per session,
symlinks the add-on, and starts Anki with a fresh profile. All tests share one
session-scoped Anki instance to avoid the ~4s startup cost per test.

### Integration tests (require Anki runtime)

`tests/test_integration_story_generation.py` opens a real `anki.Collection` on a temp
SQLite file and exercises the full path from SQL queries through field extraction to story
rendering (LLM call mocked). These tests skip automatically when `anki.collection` is not
importable, but run inside Anki's uv (use path from `python3 scripts/dev.py info`):

```bash
"$(python3 scripts/dev.py info 2>&1 | grep 'Anki Python:' | sed 's/Anki Python: *//')" \
    -m pytest tests/test_integration_story_generation.py -v
```

If any test breaks after an Anki upgrade, the failure pinpoints which `col.*` API changed.

### Surviving Anki API changes

`db_helpers.py` wraps every `col.*` API call. `tests/test_db_helpers.py` is a living
contract for that surface — run it after any Anki upgrade:

```bash
python3 scripts/dev.py test    # includes db_helpers and integration tests
```

Additional protection layers:
1. **Integration tests** (`test_integration_story_generation.py`) run real SQL against a real
   collection — schema or API changes surface here first.
2. **mypy + anki-stubs** — the `anki` package ships its own type stubs; `python3 scripts/dev.py typecheck`
   uses them and catches API signature changes before runtime.
3. **col methods used** — `db_helpers.py` has a comment block listing the exact col methods
   used: `models.all_names_and_ids`, `models.get`, `decks.all_names_and_ids`,
   `decks.get_current_id`, `decks.name`, `sched._is_finished`.

### What tests can't catch (manual checks after an Anki update)

| Risk | How to detect | Where to look |
|---|---|---|
| Hook name changed | Error popup on Anki startup | `aqt/gui_hooks.py` in Anki's site-packages |
| `revlog` schema changed | Query returns nothing; no list shown | Raw SQL in `get_problematic_cards()` |

Anki's site-packages path (for reading source):
```
~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages/
```

---

## Coverage

Measure test coverage using `pytest-cov`:

```bash
python3 scripts/dev.py coverage    # terminal report with missing lines
```

Coverage is configured in `pyproject.toml` under `[tool.coverage.*]`:
- Source: `addon/anki_short_story/`
- Omits: `vendor/` (bundled dependencies)

Use the `/test` skill in Claude Code for an AI-assisted analysis that classifies uncovered lines as either actionable (needs tests) or acceptable (UI/Anki integration glue).

---

## SonarQube (static analysis + coverage)

`sonar-project.properties` configures a local SonarQube instance at `http://localhost:9000`.

**Prerequisites**: SonarQube server running locally and `sonar-scanner` CLI installed (`brew install sonar-scanner`).

**Step 1 — generate the XML coverage report** (SonarQube requires this format):

```bash
ANKI_PYTHON="$(python3 scripts/dev.py info 2>&1 | grep 'Anki Python:' | sed 's/Anki Python: *//')"
"$ANKI_PYTHON" -m pytest tests/ --cov --cov-report=xml   # writes coverage.xml
```

**Step 2 — run the scanner:**

```bash
sonar-scanner
```

Results appear at **http://localhost:9000/dashboard?id=anki-short-story**.

Key settings from `sonar-project.properties`:

| Setting | Value |
|---------|-------|
| `sonar.sources` | `addon/anki_short_story` |
| `sonar.tests` | `tests` |
| `sonar.exclusions` | `**/vendor/**`, `__pycache__`, `.pyc`, `.pytest_cache`, `.venv` |
| `sonar.python.coverage.reportPaths` | `coverage.xml` |

---

## Linter (ruff)

Only bug-detection rules are enabled — no style or formatting opinions:

| Rule set | What it catches |
|---|---|
| **F** (Pyflakes) | Undefined names, unused imports, redefined variables, star-import pollution |
| **E9** (pycodestyle) | Syntax errors — the module won't even load |
| **B** (flake8-bugbear) | Mutable default arguments, bare `except`, unreachable code after `return`, … |
| **C90** (mccabe) | Functions with cyclomatic complexity > 10 |
| **I** (isort) | Import ordering: stdlib → third-party → first-party |

Configuration is in `pyproject.toml` under `[tool.ruff.lint]`.

---

## Type checker (mypy)

Checks addon code for type errors — wrong types, missing returns, bad calls. Configured for gradual typing (doesn't require annotations everywhere, but checks what's there).

Key settings (all in `pyproject.toml` under `[tool.mypy]`):
- `warn_return_any` — catches functions returning untyped values
- `warn_unreachable` — dead code after returns/raises
- `strict_equality` — catches nonsensical comparisons
- `check_untyped_defs` — checks function bodies even without annotations

Tests are excluded (they use mocked Anki modules that confuse mypy).

---

## Complexity (radon)

Reports functions with cyclomatic complexity grade C or worse (>10). Grades: A(1–5) B(6–10) C(11–15) D(16–20) E(21–25) F(26+). Use `--ignore vendor` to skip bundled dependencies.

---

## Dead code (vulture)

Finds unreachable functions, unused imports, and dead variables. Configured via `--min-confidence 80` to reduce noise.

```bash
python3 scripts/dev.py deadcode
```

**False positives**: Hook callbacks, re-exports, and dynamically-called functions are suppressed in `vulture_whitelist.py` at the project root. Add new entries when vulture flags a function that is legitimately used (e.g., registered via `gui_hooks.*.append()`).

Part of the `check` gate — failures block.

---

## Security (bandit)

OWASP-style security linter. Checks for subprocess injection, `eval()`, hardcoded passwords, insecure HTTP, and more.

```bash
python3 scripts/dev.py security
```

**Skipped rules** (configured in `pyproject.toml` under `[tool.bandit]`):
- `B101` — `assert` is fine; we use it for mypy type narrowing
- `B110` — `try-except-pass` used to read HTTP error bodies before logging
- `B310` — `urlopen` calls use API endpoints (https://), not user-controlled URLs
- `B311` — `random.choice` for story genre selection, not security
- `B404`, `B603`, `B607` — `subprocess` used only for macOS `open` command
- `B608` — SQL f-string variables are pre-built clauses, not user input

Part of the `check` gate — failures block.

---

## Dependencies (deptry)

Detects unused dependencies, missing dependencies, and transitive dependency usage.

```bash
python3 scripts/dev.py deps
```

Configured in `pyproject.toml` under `[tool.deptry]`. Excludes `vendor/` and `settings_ui/`. May need `per_rule_ignores` for Anki runtime packages (`aqt`, `anki`) that are bundled at runtime but not declared in `pyproject.toml`.

Part of the `check` gate — failures block.

---

## Test randomization (pytest-randomly)

`pytest-randomly` is installed as a pytest plugin and auto-activates — no separate command needed. Test order is randomized in every `pytest` / `check` run to catch hidden inter-test dependencies.

- The random seed is printed at the start of each test run
- To reproduce a failure with the same order: `pytest -p randomly -p no:randomly` (disable), or pass the seed: `pytest --randomly-seed=12345`
- To disable entirely: `pytest -p no:randomly`

---

## Mutation testing (mutmut)

Mutmut introduces small code mutations (changing operators, removing statements) and checks if tests catch them. Useful for measuring test effectiveness.

```bash
python3 scripts/dev.py muttest                                        # run on all configured paths
python3 scripts/dev.py muttest -- --paths-to-mutate=addon/anki_short_story/errors.py  # target one module
```

**NOT** part of the `check` gate — it's slow (minutes to hours) and opt-in only.

Configured in `pyproject.toml` under `[tool.mutmut]`.

---

## Standalone tools (pyflakes, mccabe)

`pyflakes` and `mccabe` are also installed as standalone packages. Ruff already covers both (`F` rules = pyflakes, `C90` = mccabe), but the standalone versions are available for targeted per-file checks or CI integration.

---

## Architecture tests

Architecture boundary enforcement uses **two complementary tools**:

### 1. Import linter (declarative contracts)

`import-linter` provides declarative contracts in `pyproject.toml` under `[tool.importlinter]`.
It checks **direct (non-transitive) imports** between module groups.

```bash
python3 scripts/dev.py arch    # check all contracts
```

> **Note:** `import-linter 2.x` adds only the current working directory to `sys.path`, so
> `PYTHONPATH=addon` is required to make `anki_short_story` importable.

**Contracts enforced:**

| Contract | What it catches |
|----------|----------------|
| `pure-no-upper-layers` | Pure module directly importing UI or settings-layer module |
| `settings-tabs-no-ui-or-bridge` | Settings tab directly importing UI module |
| `no-direct-core-logic` | UI/settings tab directly importing `llm` or `prompt` |
| `settings-commands-no-sibling-tabs` | `settings/commands.py` directly importing `settings/initial_state.py` |

Contract `no-direct-core-logic` uses `allow_indirect_imports = true`. All others use strict transitive checking. All contracts use `exclude_type_checking_imports = true`.

When adding a new settings-tab module, update three places in `pyproject.toml`:
- `pure-no-upper-layers` `forbidden_modules` — prevent pure modules importing it
- `settings-tabs-no-ui-or-bridge` `source_modules` — subject it to the settings-tab rules
- `no-direct-core-logic` `source_modules` — prevent it from importing `llm`/`prompt`

### 2. AST-based architecture tests (custom rules)

`tests/test_architecture/` uses Python's `ast` module to parse source files and enforce
module boundary rules that import-linter cannot express. No new dependencies — just stdlib
`ast` + `pathlib`. Layer definitions and AST helpers live in `tests/test_architecture/conftest.py`.

**Rules enforced** (active rules: 1, 4–7, 9–14; rules 2, 3, 8 removed after Svelte migration):

| # | Rule | What it catches |
|---|------|----------------|
| 1 | Pure modules: no `aqt`/`anki` at module level | Someone adds `from aqt import mw` to `llm.py` |
| 4 | No circular dependencies | A → B → A via relative imports |
| 5 | Every `.py` file must be classified | New module added without updating layer sets |
| 6 | UI + settings: no core logic imports (any level) | `congrats_page.py` importing `llm` or `prompt` even inside a function |
| 7 | Settings tabs: no UI imports (any scope) | `settings/commands.py` lazily importing `congrats_page` |
| 9 | All settings must be used, no orphans | Dead config key not referenced anywhere in code |
| 10 | Database access restricted to PURE layer | UI module calling `col.db` directly instead of `db_helpers` |
| 11 | `settings/__init__.py` is a pure shell | `QTabWidget` or `QDialogButtonBox` found in settings init |
| 12 | Deleted tab files must not exist | Old `settings/ai_tab.py` accidentally re-created |
| 13 | `settings/commands.py` imports only PURE layer | Commands module importing a UI or settings module |
| 14 | Leaf modules (`_version`, `errors`) have zero addon imports | `errors.py` importing `llm` (would silently execute hooks) |

Rule 1 checks module-level imports only (TYPE_CHECKING guards and function-level imports are allowed). Rules 6, 7, 13 check ALL imports including lazy/function-level ones.

```bash
python3 scripts/dev.py test    # includes architecture tests (tests/test_architecture/)
```

When adding a new module, add its name to the appropriate layer set in `tests/test_architecture/conftest.py`. The completeness test (rule 5) will fail until you do.

**Visualizing the import graph (pydeps):**

`pydeps` generates interactive SVG graphs from bytecode and highlights import cycles:

```bash
# pydeps needs graphviz: brew install graphviz
# Install into Anki's Python (use path from: python3 scripts/dev.py info)
ANKI_PYTHON="$(python3 scripts/dev.py info 2>&1 | grep 'Anki Python:' | sed 's/Anki Python: *//')"
"$ANKI_PYTHON" -m pip install pydeps

# Generate SVG of the addon's import graph (3 levels deep)
"$ANKI_PYTHON" -m pydeps addon/anki_short_story \
    --max-module-depth=3 \
    --no-show \
    --output /tmp/addon_imports.svg

open /tmp/addon_imports.svg
```

This complements the automated Rule 4 cycle detection with a human-readable picture.

**Rule 4 note:** The cycle detector uses `get_all_imports` (not just module-level imports), so
lazy function-level circular imports (e.g. A lazily imports B inside a function, B lazily imports A)
are also caught.

---

## Svelte UI tests (Settings UI)

All 6 settings tabs are implemented as a single Svelte 5 webview. The source lives in `settings_ui/` with a separate test suite using **Vitest** and **@testing-library/svelte**.

### Running Svelte tests

```bash
python3 scripts/dev.py test-svelte    # vitest run (non-interactive, single pass)
```

First-time setup (only needed after cloning or updating `package.json`):

```bash
python3 scripts/dev.py setup    # installs dev deps, symlink, and npm install
```

### Svelte test files

| Test file | What it covers |
|---|---|
| `tests/bridge.test.ts` | `pycmd()` wrapper, command serialisation |
| `tests/async-jobs.test.ts` | Async job tracking, completion callbacks |
| `tests/logger.test.ts` | Logging infrastructure |
| `tests/tabs/ai-tab.test.ts` | API key, model, provider selection |
| `tests/tabs/fields-tab.test.ts` | Note type field mappings, auto-detect |
| `tests/tabs/params-tab.test.ts` | Card limit, days back, strategy, show on congrats |
| `tests/tabs/prompt-tab.test.ts` | Prompt template editor, validate/preview/reset |
| `tests/tabs/tts-tab.test.ts` | TTS provider, voice, model settings |
| `tests/tabs/tweaks-tab.test.ts` | Tweak button configuration |
| `tests/components/async-status.test.ts` | Async operation status indicator |
| `tests/components/note-type-mapping.test.ts` | Per-note-type field mapping component |

### Rebuilding the bundle after Svelte changes

Python inlines the compiled JS/CSS into the webview HTML. After editing any `.svelte` or `.ts` source file you **must** rebuild before Anki picks up the changes:

```bash
python3 scripts/dev.py build-ui    # outputs to addon/anki_short_story/templates/settings/
```

Then restart Anki (or use Tools → Add-ons → Reload for supported Anki versions). The two bundle files (`settings_bundle.js`, `settings_bundle.css`) are committed to git so that Anki users without Node.js can still install the add-on.

---

## Adding tests

1. Put new logic in `addon/anki_short_story/` (a new sibling module or inside
   `problematic_cards.py`).  Avoid putting logic in `__init__.py`.
2. Write tests in `tests/`.  The `_col()` helper in `test_problematic_cards.py`
   shows the mocking pattern — replicate it for new collection-dependent code.
3. Run `python3 scripts/dev.py test` before pushing.
