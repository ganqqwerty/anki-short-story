Run test coverage analysis and provide an intelligent assessment of uncovered code.

## Steps

1. Run coverage:
```bash
export UV=/Applications/Anki.app/Contents/MacOS/uv
$UV run pytest --cov --cov-report=term-missing 2>&1
```

2. Read the coverage output and analyze each module's uncovered lines.

3. For each module with < 100% coverage, read the actual uncovered lines from the source file to understand what they do.

4. Classify each uncovered region into one of these categories:

### Needs tests (actionable)
Pure logic, data transformations, error handling paths, parsers, validators — code that can be unit tested without Anki running:
- Functions in `problematic_cards.py`, `prompt.py`, `story_service.py`, `bridge_handler.py`, `llm.py`, `templates.py`
- Error branches, edge cases, input validation
- Data transformation logic

### Acceptable gaps (not actionable)
Code that inherently requires a running Anki instance or Qt environment:
- **`__init__.py`**: Hook wiring, menu setup, `profile_did_open` handler — thin glue code
- **`congrats_page.py`**: DOM injection via `mw.web.eval()`, webview bridge callbacks
- **`reviewer_menu.py`**: Qt dialog creation, `AnkiWebView` setup, menu integration
- **`settings.py`**, **`settings_fields_tab.py`**, **`settings_ai_tab.py`**, **`settings_params_tab.py`**: Qt widget creation, dialog layout, signal wiring
- Any code that directly calls `aqt.*` or `PyQt6.*` APIs

5. Provide a summary in this format:

```
## Coverage Summary

**Overall**: XX%

### Modules with actionable gaps

| Module | Coverage | Uncovered lines | What to test |
|--------|----------|-----------------|--------------|
| ...    | ...      | ...             | ...          |

### Modules with acceptable gaps (UI/Anki integration)

| Module | Coverage | Why it's OK |
|--------|----------|-------------|
| ...    | ...      | ...         |

### Recommendations
- Prioritized list of what to test next, ordered by impact
```
