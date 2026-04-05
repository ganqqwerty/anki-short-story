# Gotchas

Lessons learned from real bugs or surprising behaviours in this codebase.

---

## `from package import name` executes the entire `__init__.py`

```python
# Looks innocent — just grabbing a version string
from .. import __version__
```

This executes `anki_short_story/__init__.py` in full: registers Anki hooks,
imports `congrats_page`, `reviewer_menu`, `deck_browser_menu`, sets up logging
and the debugger hook — all to read `"0.1.0"`.

**Why it matters here:** `initial_state.py` and `story_dialog.py` both did this
to display the version. Every import of either module transitively dragged in the
whole UI layer, inflating the import graph and creating invisible coupling that
import-linter flagged as architectural violations.

**Fix:** Extract the value into a standalone leaf module with no imports of its
own (`_version.py`). Re-export from `__init__.py` so the public name still works.

```python
# _version.py — no imports, no side effects
__version__ = "0.1.0"

# __init__.py — re-export so `anki_short_story.__version__` still works
from ._version import __version__  # noqa: F401

# callers — import the leaf directly
from ._version import __version__      # same package
from .._version import __version__     # sub-package
```

**General rule:** If a value is needed by many modules, store it in a module that
imports nothing. The dependency graph should have leaves at the bottom — not
entry points.

---

## E2E suite pitfalls

When writing or modifying e2e tests, read **[E2E_TESTING.md § Pitfalls we've already hit](E2E_TESTING.md#pitfalls-weve-already-hit-read-before-touching-the-suite)** first. Summary:

1. **Polling helpers that wait for "any non-None result" return too early** — use `wait_for_js_condition(..., predicate=...)`, not `wait_for_js`, for any "wait until the DOM has X" check.
2. **Qt WebEngine profile teardown deadlocks with `exec=False`** — the `pytest_sessionfinish` hook in `e2e/conftest.py` does `os._exit()` to bypass it; do not remove that hook.
3. **Anki's child subprocesses (`mpv`, `waitress`) inherit pytest's stdout fd** and prevent `scripts/dev.py`'s pipe reader from seeing EOF; the same hook `SIGKILLs` them before exiting.
4. **Svelte only renders results for jobs it initiated via `startAsyncOp`** — tests that need DOM state updated after a backend call must click the real button, not dispatch the bridge command directly.
5. **Backend lemma recovery only scans the cards in the current request**, not the whole deck — seed revlog so `most_fails` picks the right cards (see `collection_with_linkable_cards`).
