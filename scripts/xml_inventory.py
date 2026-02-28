#!/usr/bin/env python3
"""Extract the current state of all addon modules and output JSON to stdout.

Uses grimp (bundled with import-linter) for import extraction and ast for
public API extraction. Designed to be run via `python3 scripts/dev.py xml-inventory`.

Must be run with Anki's Python and PYTHONPATH=addon.
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ADDON_ROOT = Path(__file__).resolve().parent.parent / "addon" / "anki_short_story"
CONFTEST_PATH = Path(__file__).resolve().parent.parent / "tests" / "test_architecture" / "conftest.py"


# ---------------------------------------------------------------------------
# Layer extraction from conftest.py
# ---------------------------------------------------------------------------

def _extract_layers() -> dict[str, str]:
    """Parse conftest.py to extract module → layer assignments.

    Returns a dict mapping module names (e.g. 'llm', 'settings.commands')
    to layer names (e.g. 'pure', 'settings_tab').
    """
    tree = ast.parse(CONFTEST_PATH.read_text())
    layer_map: dict[str, str] = {}
    set_vars = {
        "PURE_MODULES": "pure",
        "UI_MODULES": "ui",
        "SETTINGS_MODULES": "settings",
        "SETTINGS_TAB_MODULES": "settings_tab",
        "ENTRY_POINT": "entry",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in set_vars:
                    layer_name = set_vars[target.id]
                    if isinstance(node.value, ast.Set):
                        for elt in node.value.elts:
                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                layer_map[elt.value] = layer_name
    # Sub-modules inherit from parent packages.
    # e.g. conftest has 'settings.auto_mapping' → 'pure'
    # so 'settings.auto_mapping.mapper' should also be 'pure'
    return layer_map


def _lookup_layer(conftest_name: str, layer_map: dict[str, str]) -> str:
    """Look up layer for a module, trying parent packages if exact match not found."""
    if conftest_name in layer_map:
        return layer_map[conftest_name]
    # Try parent packages (most specific first)
    parts = conftest_name.split(".")
    for i in range(len(parts) - 1, 0, -1):
        parent = ".".join(parts[:i])
        if parent in layer_map:
            return layer_map[parent]
    return "unknown"


# ---------------------------------------------------------------------------
# Module discovery
# ---------------------------------------------------------------------------

def _discover_modules() -> list[str]:
    """Find all addon .py modules (excluding vendor/)."""
    modules: list[str] = []
    for py_file in sorted(ADDON_ROOT.rglob("*.py")):
        rel = py_file.relative_to(ADDON_ROOT)
        parts = list(rel.parts)
        # Skip vendor/
        if "vendor" in parts:
            continue
        # Convert path to module name
        if parts[-1] == "__init__.py":
            if len(parts) == 1:
                module_name = "__init__"
            else:
                module_name = "/".join(parts[:-1]) + "/__init__"
        else:
            module_name = "/".join(parts)[:-3]  # strip .py
        modules.append(module_name)
    return modules


def _module_to_dotted(module_name: str) -> str:
    """Convert XML-style module name to Python dotted notation.

    '__init__' → 'anki_short_story'
    'settings/__init__' → 'anki_short_story.settings'
    'llm' → 'anki_short_story.llm'
    'settings/commands' → 'anki_short_story.settings.commands'
    """
    if module_name == "__init__":
        return "anki_short_story"
    clean = module_name.replace("/__init__", "").replace("/", ".")
    return f"anki_short_story.{clean}"


def _module_to_conftest_name(module_name: str) -> str:
    """Convert XML-style module name to conftest.py layer name.

    '__init__' → '__init__'
    'settings/__init__' → 'settings'
    'llm' → 'llm'
    'settings/commands' → 'settings.commands'
    'settings/auto_mapping/__init__' → 'settings.auto_mapping'
    """
    if module_name == "__init__":
        return "__init__"
    clean = module_name.replace("/__init__", "").replace("/", ".")
    return clean


def _module_to_file(module_name: str) -> str:
    """Convert module name to file path relative to addon root.

    '__init__' → '__init__.py'
    'settings/commands' → 'settings/commands.py'
    'settings/__init__' → 'settings/__init__.py'
    """
    if module_name.endswith("/__init__"):
        return module_name + ".py"
    return module_name + ".py"


# ---------------------------------------------------------------------------
# Import extraction via grimp
# ---------------------------------------------------------------------------

def _extract_imports_grimp() -> dict[str, list[str]]:
    """Use grimp to extract internal imports for each module.

    Returns dict mapping XML module names to lists of XML module names they import.
    """
    import grimp  # type: ignore[import-untyped]

    graph = grimp.build_graph(
        "anki_short_story",
        include_external_packages=False,
        exclude_type_checking_imports=True,
    )

    # Build reverse mapping: dotted → xml name
    all_modules = _discover_modules()
    dotted_to_xml: dict[str, str] = {}
    for m in all_modules:
        dotted_to_xml[_module_to_dotted(m)] = m

    result: dict[str, list[str]] = {}
    for module_name in all_modules:
        dotted = _module_to_dotted(module_name)
        if dotted not in graph.modules:
            result[module_name] = []
            continue
        imported = graph.find_modules_directly_imported_by(dotted)
        # Convert back to XML names, filtering to only internal modules
        xml_imports: list[str] = []
        for imp in sorted(imported):
            if imp in dotted_to_xml:
                target = dotted_to_xml[imp]
                if target != module_name:  # skip self
                    xml_imports.append(target)
        result[module_name] = xml_imports
    return result


# ---------------------------------------------------------------------------
# Public API extraction via AST
# ---------------------------------------------------------------------------

def _extract_public_api(module_name: str) -> dict[str, list[dict[str, str]]]:
    """Extract public API items from a module's source file.

    Returns dict with keys: functions, classes, constants.
    """
    filepath = ADDON_ROOT / _module_to_file(module_name)
    if not filepath.is_file():
        return {"functions": [], "classes": [], "constants": []}

    try:
        tree = ast.parse(filepath.read_text())
    except SyntaxError:
        return {"functions": [], "classes": [], "constants": []}

    functions: list[dict[str, str]] = []
    classes: list[dict[str, str]] = []
    constants: list[dict[str, str]] = []

    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            sig = _format_function_sig(node)
            functions.append({"name": node.name, "signature": sig})
        elif isinstance(node, ast.AsyncFunctionDef) and not node.name.startswith("_"):
            sig = _format_function_sig(node)
            functions.append({"name": node.name, "signature": sig})
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            methods = _extract_public_methods(node)
            classes.append({"name": node.name, "methods": methods})
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and _is_public_constant(target.id):
                    constants.append({"name": target.id})
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if _is_public_constant(node.target.id):
                constants.append({"name": node.target.id})

    # Detect re-exports: items imported and listed in __all__
    all_names = _extract_all_list(tree)
    if all_names:
        exported_names = set(all_names) - {f["name"] for f in functions} - {c["name"] for c in classes} - {c["name"] for c in constants}
        for name in sorted(exported_names):
            # Check if it's imported (re-exported)
            for imp_node in tree.body:
                if isinstance(imp_node, ast.ImportFrom):
                    for alias in imp_node.names:
                        actual_name = alias.asname or alias.name
                        if actual_name == name:
                            # Determine if it's a function/class by convention (lowercase = function)
                            if name[0].isupper():
                                classes.append({"name": name, "methods": [], "reexport": True})
                            else:
                                functions.append({"name": name, "signature": "(re-export)", "reexport": True})

    return {"functions": functions, "classes": classes, "constants": constants}


def _is_public_constant(name: str) -> bool:
    """Check if a name qualifies as a public constant.

    Public constants are ALL_CAPS names that don't start with _ (except __dunder__).
    """
    if name == "__all__":
        return False
    if name.startswith("_") and not (name.startswith("__") and name.endswith("__")):
        return False
    return name.isupper() or (name.startswith("__") and name.endswith("__"))


def _extract_all_list(tree: ast.Module) -> list[str]:
    """Extract names from __all__ = [...] if present."""
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__all__":
                    if isinstance(node.value, ast.List):
                        return [
                            elt.value for elt in node.value.elts
                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                        ]
    return []


def _format_function_sig(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """Format a function's argument signature."""
    args = node.args
    parts: list[str] = []
    # Regular args
    num_defaults = len(args.defaults)
    num_args = len(args.args)
    for i, arg in enumerate(args.args):
        name = arg.arg
        if name == "self" or name == "cls":
            continue
        annotation = ""
        if arg.annotation:
            annotation = f": {ast.unparse(arg.annotation)}"
        default_idx = i - (num_args - num_defaults)
        if default_idx >= 0:
            default_val = ast.unparse(args.defaults[default_idx])
            parts.append(f"{name}{annotation}={default_val}")
        else:
            parts.append(f"{name}{annotation}")
    # *args
    if args.vararg:
        parts.append(f"*{args.vararg.arg}")
    # keyword-only args
    for i, arg in enumerate(args.kwonlyargs):
        name = arg.arg
        annotation = ""
        if arg.annotation:
            annotation = f": {ast.unparse(arg.annotation)}"
        if i < len(args.kw_defaults) and args.kw_defaults[i] is not None:
            default_val = ast.unparse(args.kw_defaults[i])
            parts.append(f"{name}{annotation}={default_val}")
        else:
            parts.append(f"{name}{annotation}")
    # **kwargs
    if args.kwarg:
        parts.append(f"**{args.kwarg.arg}")
    return f"({', '.join(parts)})"


# Qt method overrides that shouldn't be tracked as custom public API
_QT_OVERRIDES = {
    "closeEvent", "showEvent", "hideEvent", "resizeEvent", "paintEvent",
    "keyPressEvent", "keyReleaseEvent", "mousePressEvent", "mouseReleaseEvent",
    "mouseMoveEvent", "wheelEvent", "focusInEvent", "focusOutEvent",
    "enterEvent", "leaveEvent", "changeEvent", "timerEvent",
    "sizeHint", "minimumSizeHint", "event", "eventFilter",
}


def _extract_public_methods(class_node: ast.ClassDef) -> list[str]:
    """Extract public method names from a class (excluding Qt overrides)."""
    methods: list[str] = []
    for node in class_node.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.name.startswith("_") and node.name not in _QT_OVERRIDES:
                methods.append(node.name)
    return methods


# ---------------------------------------------------------------------------
# Template discovery
# ---------------------------------------------------------------------------

def _discover_templates() -> list[dict[str, str]]:
    """Find all HTML templates."""
    templates_dir = ADDON_ROOT / "templates"
    if not templates_dir.is_dir():
        return []
    result: list[dict[str, str]] = []
    for html_file in sorted(templates_dir.rglob("*.html")):
        rel = html_file.relative_to(ADDON_ROOT)
        result.append({"file": str(rel)})
    return result


# ---------------------------------------------------------------------------
# Map XML layer names to conftest layer names
# ---------------------------------------------------------------------------

XML_LAYER_TO_CONFTEST: dict[str, list[str]] = {
    "entry": ["entry"],
    "ui": ["ui"],
    "settings": ["settings"],
    "settings_tab": ["settings_tab"],
    "pure": ["pure"],
    "leaf": ["pure"],  # conftest merges leaf into pure
}


def _conftest_layer_to_xml(conftest_layer: str) -> str:
    """Map conftest layer name to XML layer name."""
    mapping = {
        "entry": "entry",
        "ui": "ui",
        "settings": "settings",
        "settings_tab": "settings_tab",
        "pure": "pure",  # Will need leaf detection separately
    }
    return mapping.get(conftest_layer, conftest_layer)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def build_inventory() -> dict:
    """Build the complete module inventory."""
    all_modules = _discover_modules()
    layer_map = _extract_layers()
    imports_map = _extract_imports_grimp()
    templates = _discover_templates()

    modules: list[dict] = []
    for module_name in all_modules:
        conftest_name = _module_to_conftest_name(module_name)
        conftest_layer = _lookup_layer(conftest_name, layer_map)
        xml_layer = _conftest_layer_to_xml(conftest_layer)
        public_api = _extract_public_api(module_name)
        imports = imports_map.get(module_name, [])

        # Detect leaf: module has zero internal imports
        is_leaf = len(imports) == 0

        modules.append({
            "name": module_name,
            "file": _module_to_file(module_name),
            "conftest_layer": conftest_layer,
            "xml_layer": xml_layer,
            "is_leaf": is_leaf,
            "imports": imports,
            "public_api": public_api,
        })

    # Build flat dependency list
    all_deps: list[dict[str, str]] = []
    for m in modules:
        for imp in m["imports"]:
            all_deps.append({"from": m["name"], "to": imp})

    return {
        "modules": modules,
        "templates": templates,
        "dependencies": all_deps,
        "statistics": {
            "total_modules": len(modules),
            "leaf_modules": sum(1 for m in modules if m["is_leaf"]),
            "total_dependencies": len(all_deps),
        },
    }


def main() -> None:
    inventory = build_inventory()
    json.dump(inventory, sys.stdout, indent=2)
    print()  # trailing newline


if __name__ == "__main__":
    main()
