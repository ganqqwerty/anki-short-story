"""Rule 14 — Leaf modules must have zero addon imports.

_version and errors are declared leaf modules: they have no dependencies on
any other addon module. This prevents the GOTCHAS failure mode where importing
a 'leaf' for a single value (e.g. __version__) silently executes __init__.py
with all its hooks and UI registrations.

Import-linter cannot express "this module has zero addon imports" cleanly
(it would require listing every other module as forbidden). AST is the right
tool here.
"""

import pytest

from .conftest import _module_files, get_all_imports

LEAF_MODULES = {"_version", "errors"}


@pytest.mark.parametrize("module_name", sorted(LEAF_MODULES))
def test_leaf_has_no_relative_imports(module_name: str) -> None:
    """Leaf modules must contain no relative imports (no addon dependencies)."""
    files = _module_files(module_name)
    assert files, f"No files found for module '{module_name}' — update LEAF_MODULES if deleted"

    for path in files:
        imports = get_all_imports(path)
        relative = [m for m in imports if m.startswith(".")]
        assert relative == [], (
            f"{path.name} is declared a leaf module but imports addon modules: {relative}\n"
            "Leaf modules must have zero addon dependencies to be safely importable "
            "without triggering __init__.py side-effects."
        )
