"""Rule 11 — settings/__init__.py must be a pure shell.

After the Svelte migration, settings/__init__.py must not contain any Qt
tab widgets, dialog button boxes, or calls to create_*_tab factory functions.
These patterns belong to the old PyQt tab-based architecture.
"""

import ast
from pathlib import Path

from .conftest import ADDON_DIR

SETTINGS_INIT = ADDON_DIR / "settings" / "__init__.py"

FORBIDDEN_NAMES = {
    "QTabWidget",
    "QDialogButtonBox",
}


def _load_tree() -> ast.Module:
    return ast.parse(SETTINGS_INIT.read_text(encoding="utf-8"))


def _collect_all_names(tree: ast.Module) -> set[str]:
    """Collect all Name node ids and Attribute node attrs in the AST."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
    return names


def _collect_all_calls(tree: ast.Module) -> list[str]:
    """Collect all function call names (simple identifiers only)."""
    calls: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                calls.append(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                calls.append(node.func.attr)
    return calls


def test_settings_init_no_qtab_widget() -> None:
    """settings/__init__.py must not reference QTabWidget."""
    tree = _load_tree()
    names = _collect_all_names(tree)
    assert "QTabWidget" not in names, (
        "settings/__init__.py references QTabWidget — "
        "remove Qt tab widgets from the shell (use the Svelte UI instead)"
    )


def test_settings_init_no_qdialog_button_box() -> None:
    """settings/__init__.py must not reference QDialogButtonBox."""
    tree = _load_tree()
    names = _collect_all_names(tree)
    assert "QDialogButtonBox" not in names, (
        "settings/__init__.py references QDialogButtonBox — "
        "remove Qt button boxes from the shell (OK/Cancel handled by Svelte)"
    )


def test_settings_init_no_create_tab_calls() -> None:
    """settings/__init__.py must not call create_*_tab factory functions."""
    tree = _load_tree()
    calls = _collect_all_calls(tree)
    bad = [c for c in calls if c.startswith("create_") and c.endswith("_tab")]
    assert not bad, (
        f"settings/__init__.py calls Qt tab factory functions: {bad!r}\n"
        "Remove these — each tab is now a Svelte component."
    )
