# Testing and linting

## Quick start

```bash
# uv is bundled with Anki — use its copy (or install uv independently)
export UV=/Applications/Anki.app/Contents/MacOS/uv

$UV run pytest          # run tests
$UV run ruff check      # run linter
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
| **story_handler.py** ||
| Bridge command parsing | generate_story: and open_browser: command formats, JSON parsing, large IDs |

### How it works

Tests live in `tests/`.  `conftest.py` injects mock modules for `aqt` and
`anki` into `sys.modules` so that the add-on package can be imported in a
normal Python process — no running Anki required.

**Test files**:
- `test_problematic_cards.py` - Tests for SQL queries, HTML generation, field mapping, interactive UI (58 tests)
- `test_prompt.py` - Tests for Jinja2 prompt rendering (9 tests)
- `test_story_handler.py` - Tests for bridge command parsing (7 tests)
- `test_story_service.py` - Tests for pure story generation logic (21 tests)

Pure functions in `problematic_cards.py`, `prompt.py`, and `story_handler.py` are tested directly.
`__init__.py` is thin hook-wiring glue; keep it that way so that new logic is automatically
testable. UI modules (`overview_ui.py`, settings) require Anki and are verified manually.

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

## Linter

Only bug-detection rules are enabled — no style or formatting opinions:

| Rule set | What it catches |
|---|---|
| **F** (Pyflakes) | Undefined names, unused imports, redefined variables, star-import pollution |
| **E9** (pycodestyle) | Syntax errors — the module won't even load |
| **B** (flake8-bugbear) | Mutable default arguments, bare `except`, unreachable code after `return`, … |

Configuration is in `pyproject.toml` under `[tool.ruff.lint]`.

---

## Adding tests

1. Put new logic in `addon/anki_short_story/` (a new sibling module or inside
   `problematic_cards.py`).  Avoid putting logic in `__init__.py`.
2. Write tests in `tests/`.  The `_col()` helper in `test_problematic_cards.py`
   shows the mocking pattern — replicate it for new collection-dependent code.
3. Run `$UV run pytest` before pushing.
