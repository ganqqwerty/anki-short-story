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
