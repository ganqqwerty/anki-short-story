# Testing and linting

## Quick start

```bash
# uv is bundled with Anki — use its copy (or install uv independently)
export UV=/Applications/Anki.app/Contents/MacOS/uv

$UV run pytest          # run tests
$UV run ruff check      # run linter (includes pyflakes + mccabe)
$UV run mypy            # static type checking
$UV run pyflakes addon/anki_short_story/*.py  # standalone pyflakes
$UV run radon cc addon/anki_short_story/ --min C --ignore vendor --show-complexity  # complexity
$UV run python -m mccabe --min 10 addon/anki_short_story/<file>.py  # standalone mccabe per file
```

`uv` reads `pyproject.toml`, auto-creates a venv, installs `pytest` and `ruff`
on first run, and caches everything.  Subsequent runs are fast.

---

## Tests

### What's tested

| Module / function | What's verified |
|---|---|
| **problematic_cards.py** ||
| `_strip_html` | Tag removal, whitespace collapsing, edge cases |
| `get_problematic_cards` | SQL: correct date boundary, ease=1 filter, type!=4 filter, ORDER BY … DESC, LIMIT 10 |
| `build_html` | First-field extraction, HTML stripping, deleted-card resilience, empty-field placeholder, Again-count display, json.dumps safety, config mapping logic, instruction message, interactive UI elements |
| `extract_card_data` | Field extraction with config mappings, HTML stripping, empty field handling, note type filtering, card_id inclusion |
| **prompt.py** ||
| `render_prompt` | Jinja2 template rendering, loops, conditionals, loop variables (loop.last, loop.index), invalid syntax handling |
| **story_service.py** ||
| `filter_cards_by_ids` | Card filtering for interactive word removal, None handling, empty list, order preservation, field preservation |
| `generate_story` | API key validation, card extraction, filtering, prompt rendering, LLM call, error handling |
| **bridge_handler.py** ||
| Bridge command parsing | generate_story: and open_browser: command formats, JSON parsing, large IDs |

### How it works

Tests live in `tests/`.  `conftest.py` injects mock modules for `aqt` and
`anki` into `sys.modules` so that the add-on package can be imported in a
normal Python process — no running Anki required.

**Test files**:
- `test_problematic_cards.py` - Tests for SQL queries, HTML generation, field mapping, interactive UI
- `test_prompt.py` - Tests for Jinja2 prompt rendering
- `test_bridge_commands.py` - Tests for bridge command parsing
- `test_story_service.py` - Tests for pure story generation logic
- `test_prompt_enhancer.py` - Tests for LLM-based prompt enhancement
- `test_prompt_validator.py` - Tests for prompt template validation
- `test_auto_mapping_mapper.py` - Tests for auto-mapping orchestration
- `test_auto_mapping_parser.py` - Tests for LLM response parsing
- `test_auto_mapping_prompt.py` - Tests for auto-mapping prompt construction
- `test_auto_mapping_sampler.py` - Tests for sample card fetching
- `test_architecture/` - Architecture boundary enforcement (8 rules, one file per rule)

Pure functions in `problematic_cards.py`, `prompt.py`, and `bridge_handler.py` are tested directly.
`__init__.py` is thin hook-wiring glue; keep it that way so that new logic is automatically
testable. UI modules (`congrats_page.py`, `reviewer_menu.py`, settings) require Anki and are verified manually.

### What tests can't catch (manual checks after an Anki update)

| Risk | How to detect | Where to look |
|---|---|---|
| Hook name changed | Error popup on Anki startup | `aqt/gui_hooks.py` in Anki's site-packages |
| Congrats page DOM changed | Problematic-cards list silently disappears from the finished screen | `.congrats` class in `congrats.js` inside Anki's web bundle |
| `revlog` schema changed | Query returns nothing; no list shown | Raw SQL in `get_problematic_cards()` |

Anki's site-packages path (for reading source):
```
~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages/
```

---

## Coverage

Measure test coverage using `pytest-cov`:

```bash
$UV run pytest --cov --cov-report=term-missing          # terminal report with missing lines
$UV run pytest --cov --cov-report=html                   # HTML report in htmlcov/
```

Coverage is configured in `pyproject.toml` under `[tool.coverage.*]`:
- Source: `addon/anki_short_story/`
- Omits: `vendor/` (bundled dependencies)

Use the `/coverage` slash command in Claude Code for an AI-assisted analysis that classifies uncovered lines as either actionable (needs tests) or acceptable (UI/Anki integration glue).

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

## Standalone tools (pyflakes, mccabe)

`pyflakes` and `mccabe` are also installed as standalone packages. Ruff already covers both (`F` rules = pyflakes, `C90` = mccabe), but the standalone versions are available for targeted per-file checks or CI integration.

---

## Architecture tests

`tests/test_architecture/` uses Python's `ast` module to parse source files and enforce module boundary rules. No new dependencies — just stdlib `ast` + `pathlib`. Layer definitions and AST helpers live in `tests/test_architecture/conftest.py`.

**Rules enforced:**

| # | Rule | What it catches |
|---|------|----------------|
| 1 | Pure + bridge modules: no `aqt`/`anki` at module level | Someone adds `from aqt import mw` to `llm.py` |
| 2 | Pure + bridge modules: no imports from UI/settings | `story_service.py` importing `congrats_page` |
| 3 | Settings tab modules: self-contained | `settings/ai_tab.py` importing `llm` |
| 4 | No circular dependencies | A → B → A via relative imports |
| 5 | Every `.py` file must be classified | New module added without updating layer sets |
| 6 | UI + bridge: no core logic imports (any level) | `congrats_page.py` importing `llm` or `prompt` even inside a function |
| 7 | Settings tabs: no UI imports (any scope) | `settings/ai_tab.py` lazily importing `congrats_page` |
| 8 | Pure modules: no bridge imports (any scope) | `problematic_cards.py` importing `bridge_handler` |

Rules 1–3 check module-level imports only (TYPE_CHECKING guards and function-level imports are allowed). Rules 6–8 check ALL imports including lazy/function-level ones.

```bash
$UV run pytest tests/test_architecture/ -v   # run architecture tests only
```

When adding a new module, add its name to the appropriate layer set in `tests/test_architecture/conftest.py`. The completeness test (rule 5) will fail until you do.

---

## Adding tests

1. Put new logic in `addon/anki_short_story/` (a new sibling module or inside
   `problematic_cards.py`).  Avoid putting logic in `__init__.py`.
2. Write tests in `tests/`.  The `_col()` helper in `test_problematic_cards.py`
   shows the mocking pattern — replicate it for new collection-dependent code.
3. Run `$UV run pytest` before pushing.
