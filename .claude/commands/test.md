Run the full quality-control suite and report results with coverage analysis. If the work changes a feature, include e2e verification because a feature is not complete until `python3 scripts/dev.py test-e2e` passes.

## Setup

`scripts/dev.py` discovers Anki's Python automatically. No manual path setup needed.

```bash
python3 scripts/dev.py info    # show discovered paths and versions
python3 scripts/dev.py setup   # one-time: install dev deps, symlink, npm install
```

## Steps

Run all checks below in sequence. Collect output from each step. If a step produces failures, note them but continue to the next step so the full picture is visible before reporting.

### 1. Config schema validation

```bash
python3 scripts/dev.py config-schema 2>&1
```

### 2. Unit + architecture tests

```bash
python3 scripts/dev.py test 2>&1
```

### 3. Linter (ruff)

```bash
python3 scripts/dev.py lint 2>&1
```

### 4. Type checker (mypy)

```bash
python3 scripts/dev.py typecheck 2>&1
```

### 5. Architecture contracts (import-linter)

```bash
python3 scripts/dev.py arch 2>&1
```

### 6. Dead code (vulture)

```bash
python3 scripts/dev.py deadcode 2>&1
```

### 7. Security (bandit)

```bash
python3 scripts/dev.py security 2>&1
```

### 8. Dependencies (deptry)

```bash
python3 scripts/dev.py deps 2>&1
```

### 9. Complexity (radon)

```bash
python3 scripts/dev.py complexity 2>&1
```

If radon produces no output, all functions are grade A or B — that is a pass.

### 10. Svelte UI tests (conditional)

```bash
python3 scripts/dev.py test-svelte 2>&1
```

The script auto-skips if `settings_ui/node_modules` is missing.

### 11. Coverage

```bash
python3 scripts/dev.py coverage 2>&1
```

### 12. SonarQube

SonarQube needs a coverage XML report and has no dev.py command yet. Use the raw Anki Python path from `python3 scripts/dev.py info`:

```bash
ANKI_PYTHON="$(python3 scripts/dev.py info 2>&1 | grep 'Anki Python:' | sed 's/Anki Python: *//')"
"$ANKI_PYTHON" -m pytest tests/ --cov --cov-report=xml -q 2>&1
sonar-scanner 2>&1
```

If `sonar-scanner` fails with a connection error, the SonarQube daemon is not running. Start it with:

```bash
sonar start    # or: brew services start sonar
```

Wait ~30s for it to become ready, then re-run `sonar-scanner`. Results: http://localhost:9000/dashboard?id=anki-short-story

### 13. E2E tests

```bash
python3 scripts/dev.py test-e2e 2>&1
```

This is required for feature completeness. If the user asked for a lighter-weight check instead of full feature verification, still report clearly that e2e was skipped and the work is not fully validated.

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
| config-schema | PASS / FAIL | brief note |
| pytest | PASS / FAIL (N failures) | brief note |
| ruff | PASS / FAIL (N errors) | brief note |
| mypy | PASS / FAIL (N errors) | brief note |
| lint-imports | PASS / FAIL | brief note |
| vulture | PASS / FAIL (N items) | brief note |
| bandit | PASS / FAIL (N issues) | brief note |
| deptry | PASS / FAIL (N issues) | brief note |
| radon complexity | PASS / issues found | list any C+ functions |
| svelte tests | PASS / FAIL / skipped | brief note |
| coverage | XX% | brief note |
| sonar-scanner | PASS / FAIL / skipped | brief note |
| e2e | PASS / FAIL / skipped | brief note |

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

If all checks pass, say so clearly at the top. Also state explicitly whether e2e passed, because feature completeness depends on it.

## Note

E2E tests need the full Anki runtime with the Qt event loop and can take longer than the rest of the QC suite, but they are still required before calling a feature complete.
