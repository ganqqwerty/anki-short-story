"""Rule 13 — settings/bridge.py must only import from the PURE layer.

The bridge module is the single dispatch point for all settings UI commands.
It must remain isolated from UI and other SETTINGS_TAB modules so that it
can be tested without Qt widgets and does not create circular dependencies.

Allowed imports: standard library, PURE layer (lazy, inside functions).
Forbidden: UI_MODULES, SETTINGS_MODULES, and other SETTINGS_TAB modules
           (except settings.bridge itself is exempt from self-reference checks).
"""

from pathlib import Path

from .conftest import (
    ADDON_DIR,
    UI_MODULES,
    SETTINGS_MODULES,
    SETTINGS_TAB_MODULES,
    get_all_imports,
    _resolve_relative_import,
    _classify_import,
)

BRIDGE_PY = ADDON_DIR / "settings" / "bridge.py"

# Forbidden layer sets — bridge.py must not import these
_FORBIDDEN_LAYERS = UI_MODULES | SETTINGS_MODULES | (
    SETTINGS_TAB_MODULES - {"settings.bridge"}
)


def _get_forbidden_bridge_imports() -> list[str]:
    """Return list of forbidden imports found in bridge.py."""
    imports = get_all_imports(BRIDGE_PY)
    hits: list[str] = []
    for imp in imports:
        if not imp.startswith("."):
            continue
        resolved = _resolve_relative_import(imp, BRIDGE_PY)
        classified = _classify_import(resolved)
        if classified is not None and classified in _FORBIDDEN_LAYERS:
            hits.append(f"{imp!r} → {resolved!r} (layer: {classified!r})")
    return hits


def test_bridge_no_forbidden_imports() -> None:
    """settings/bridge.py must not import UI or SETTINGS_TAB modules."""
    hits = _get_forbidden_bridge_imports()
    assert not hits, (
        "settings/bridge.py imports from forbidden layers:\n"
        + "\n".join(f"  {h}" for h in hits)
        + "\n\nbridge.py must only import PURE layer modules (lazily, inside functions)."
    )


def test_bridge_file_exists() -> None:
    """settings/bridge.py must exist."""
    assert BRIDGE_PY.exists(), (
        f"settings/bridge.py not found at {BRIDGE_PY} — "
        "create it as part of Phase 0 migration"
    )
