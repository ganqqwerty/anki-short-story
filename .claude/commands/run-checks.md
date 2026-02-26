Run the full quality-control suite described in TESTING.md and report results.

## Setup

```bash
export UV=/Applications/Anki.app/Contents/MacOS/uv
```

## Steps

Run all checks below in sequence. Collect output from each step. If a step produces failures, note them but continue to the next step so the full picture is visible before reporting.

### 1. Tests

```bash
$UV run pytest -v 2>&1
```

### 2. Linter (ruff)

```bash
$UV run ruff check 2>&1
```

### 3. Type checker (mypy)

```bash
$UV run mypy 2>&1
```

### 4. Architecture contracts (import-linter)

```bash
PYTHONPATH=addon $UV run lint-imports 2>&1
```

### 5. Complexity (radon)

```bash
$UV run radon cc addon/anki_short_story/ --min C --ignore vendor --show-complexity 2>&1
```

If radon produces no output, all functions are grade A or B — that is a pass.

### 6. SonarQube (optional — only if sonar-scanner is available)

```bash
which sonar-scanner 2>/dev/null && (
  $UV run pytest --cov --cov-report=xml -q 2>&1
  sonar-scanner 2>&1
) || echo "sonar-scanner not found — skipping"
```

Results (if run): http://localhost:9000/dashboard?id=anki-short-story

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
| sonar-scanner | PASS / FAIL / skipped | brief note |

### Failures requiring action
<for each failing check, list the specific errors and which file/line they are in>

### Recommendations
<prioritised list of what to fix first>
```

If all checks pass, say so clearly at the top.
