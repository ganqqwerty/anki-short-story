Run the full quality-control suite and report results with coverage analysis.

## Setup

`scripts/dev.py` discovers Anki's Python automatically. To find the path:

```bash
python3 scripts/dev.py info
```

For the raw commands below, set these variables:

```bash
export ANKI_PYTHON="/Users/$USER/Library/Application Support/AnkiProgramFiles/.venv/bin/python3"
export ANKI_BIN="/Users/$USER/Library/Application Support/AnkiProgramFiles/.venv/bin"
```

**Gotcha — spaces in path:** Always inline-quote the full path (e.g. `"/Users/.../python3" -m pytest`). Assigning to a variable and expanding it can produce `(eval):1: permission denied:` in zsh.

**Gotcha — sonar-scanner after pytest failure:** If pytest exits non-zero, a `&&`-chained sonar-scanner won't run. Use `;` or run them as separate commands.

## Steps

Run all checks below in sequence. Collect output from each step. If a step produces failures, note them but continue to the next step so the full picture is visible before reporting.

### 1. Unit + architecture tests

```bash
"$ANKI_PYTHON" -m pytest tests/ -v 2>&1
```

### 2. Linter (ruff)

```bash
"$ANKI_PYTHON" -m ruff check 2>&1
```

### 3. Type checker (mypy)

```bash
"$ANKI_PYTHON" -m mypy 2>&1
```

### 4. Architecture contracts (import-linter)

Use the bin entry point (`-m importlinter` doesn't support `__main__`):

```bash
PYTHONPATH=addon "$ANKI_BIN/lint-imports" 2>&1
```

### 5. Complexity (radon)

```bash
"$ANKI_PYTHON" -m radon cc addon/anki_short_story/ --min C --ignore vendor --show-complexity 2>&1
```

If radon produces no output, all functions are grade A or B — that is a pass.

### 6. Svelte UI tests (conditional)

Only run if `settings_ui/node_modules` exists:

```bash
if [ -d settings_ui/node_modules ]; then
  (cd settings_ui && npm test) 2>&1
else
  echo "settings_ui/node_modules not found — skipping Svelte tests"
fi
```

### 7. Coverage

```bash
"$ANKI_PYTHON" -m pytest tests/ --cov --cov-report=term-missing 2>&1
```

### 8. SonarQube

Generate the XML coverage report and run the scanner:

```bash
"$ANKI_PYTHON" -m pytest tests/ --cov --cov-report=xml -q 2>&1
sonar-scanner 2>&1
```

If `sonar-scanner` fails with a connection error, the SonarQube daemon is not running. Start it with:

```bash
sonar start    # or: brew services start sonar
```

Wait ~30s for it to become ready, then re-run `sonar-scanner`. Results: http://localhost:9000/dashboard?id=anki-short-story

## Coverage analysis

After collecting the coverage output from step 7, read the uncovered lines from the source files and classify each uncovered region:

### Needs tests (actionable)
Pure logic, data transformations, error handling paths, parsers, validators — code that can be unit tested without Anki running:
- Functions in `problematic_cards.py`, `prompt.py`, `story_service.py`, `story_dialog_commands.py`, `llm.py`, `templates.py`
- Error branches, edge cases, input validation
- Data transformation logic

### Acceptable gaps (not actionable)
Code that inherently requires a running Anki instance or Qt environment:
- **`__init__.py`**: Hook wiring, menu setup, `profile_did_open` handler — thin glue code
- **`congrats_page.py`**: DOM injection via `mw.web.eval()`, webview bridge callbacks
- **`reviewer_menu.py`**, **`deck_browser_menu.py`**: Qt dialog creation, menu integration
- **`story_dialog.py`**: `AnkiWebView` setup, `QDialog` lifecycle
- **`settings/__init__.py`**: `QDialog` + `AnkiWebView` shell
- Any code that directly calls `aqt.*` or `PyQt6.*` APIs

## Report format

After all steps complete, produce a summary in this format:

```
## Quality Check Results

| Check | Status | Notes |
|-------|--------|-------|
| pytest | PASS / FAIL (N failures) | brief note |
| ruff | PASS / FAIL (N errors) | brief note |
| mypy | PASS / FAIL (N errors) | brief note |
| lint-imports | PASS / FAIL | brief note |
| radon complexity | PASS / issues found | list any C+ functions |
| svelte tests | PASS / FAIL / skipped | brief note |
| coverage | XX% | brief note |
| sonar-scanner | PASS / FAIL / skipped | brief note |

### Failures requiring action
<for each failing check, list the specific errors and which file/line they are in>

### Coverage Assessment

**Overall**: XX%

#### Modules with actionable gaps

| Module | Coverage | Uncovered lines | What to test |
|--------|----------|-----------------|--------------|
| ...    | ...      | ...             | ...          |

#### Modules with acceptable gaps (UI/Anki integration)

| Module | Coverage | Why it's OK |
|--------|----------|-------------|
| ...    | ...      | ...         |

### Recommendations
<prioritised list of what to fix first, then what to test next>
```

If all checks pass, say so clearly at the top.

## Note

E2E tests are excluded (they need the full Anki runtime with Qt event loop, ~4s startup).
Run separately: `"$ANKI_PYTHON" -m pytest e2e/ -v`
