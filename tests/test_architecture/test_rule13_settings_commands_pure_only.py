"""Rule 13 — settings/commands.py must only import from the PURE layer.

The commands module is the single dispatch point for all settings UI commands.
It must remain isolated from UI and other SETTINGS_TAB modules so that it
can be tested without Qt widgets and does not create circular dependencies.

Allowed imports: standard library, PURE layer (lazy, inside functions).
Forbidden: UI_MODULES, SETTINGS_MODULES, and other SETTINGS_TAB modules
           (except settings.commands itself is exempt from self-reference checks).
"""

from .conftest import (
    ADDON_DIR,
    UI_MODULES,
    SETTINGS_MODULES,
    SETTINGS_TAB_MODULES,
    get_all_imports,
    _resolve_relative_import,
    _classify_import,
)

COMMANDS_PY = ADDON_DIR / "settings" / "commands.py"

# Forbidden layer sets — commands.py must not import these
_FORBIDDEN_LAYERS = UI_MODULES | SETTINGS_MODULES | (
    SETTINGS_TAB_MODULES - {"settings.commands"}
)


def _get_forbidden_commands_imports() -> list[str]:
    """Return list of forbidden imports found in commands.py."""
    imports = get_all_imports(COMMANDS_PY)
    hits: list[str] = []
    for imp in imports:
        if not imp.startswith("."):
            continue
        resolved = _resolve_relative_import(imp, COMMANDS_PY)
        classified = _classify_import(resolved)
        if classified is not None and classified in _FORBIDDEN_LAYERS:
            hits.append(f"{imp!r} → {resolved!r} (layer: {classified!r})")
    return hits


def test_commands_no_forbidden_imports() -> None:
    """settings/commands.py must not import UI or SETTINGS_TAB modules."""
    hits = _get_forbidden_commands_imports()
    assert not hits, (
        "settings/commands.py imports from forbidden layers:\n"
        + "\n".join(f"  {h}" for h in hits)
        + "\n\ncommands.py must only import PURE layer modules (lazily, inside functions)."
    )


def test_commands_file_exists() -> None:
    """settings/commands.py must exist."""
    assert COMMANDS_PY.exists(), (
        f"settings/commands.py not found at {COMMANDS_PY} — "
        "create it as part of the settings command dispatcher"
    )
