"""Shared fixtures, layer definitions, and AST helpers for architecture tests."""

import ast
from pathlib import Path
from typing import Union

ADDON_DIR = Path(__file__).parent.parent.parent / "addon" / "anki_short_story"

# ---------------------------------------------------------------------------
# Layer definitions — every .py file must appear in exactly one set
# ---------------------------------------------------------------------------
PURE_MODULES = {
    "llm", "prompt", "story_service",
    "problematic_cards", "settings.auto_mapping",
    "prompt_validator", "prompt_enhancer", "tts",
    "card_strategies", "config_migration", "db_helpers",
    "hobo_mode", "errors", "_version", "story_initial_state",
    "annotated_schema", "annotated_parsing", "annotated_validation", "card_linker",
    "prompt_pipeline",
    "prompt_pipeline.types",
    "prompt_pipeline.xml_cards",
    "prompt_pipeline.template_contract",
    "prompt_pipeline.core",
    "prompt_pipeline.normal_mode",
    "prompt_pipeline.annotated_mode",
}
UI_MODULES = {"congrats_page", "reviewer_menu", "story_dialog", "deck_browser_menu", "story_dialog_commands"}
SETTINGS_MODULES = {"settings"}
SETTINGS_TAB_MODULES = {
    "settings.commands",
    "settings.initial_state",
}
ENTRY_POINT = {"__init__"}

ALL_LAYERS = (
    PURE_MODULES
    | UI_MODULES
    | SETTINGS_MODULES
    | SETTINGS_TAB_MODULES
    | ENTRY_POINT
)

# Core logic modules — must only be accessed via the service layer (story_service)
CORE_LOGIC_MODULES = {"llm", "prompt"}

ANKI_PREFIXES = ("aqt", "anki")


# ---------------------------------------------------------------------------
# Module resolution — handles dotted names, single .py files and packages
# ---------------------------------------------------------------------------
def _module_files(module_name: str) -> list[Path]:
    """Return all .py files for a module (single file or package).

    Handles dotted names like ``settings.ai_tab`` by resolving to the
    appropriate path under ADDON_DIR.
    """
    parts = module_name.split(".")
    base = ADDON_DIR / Path(*parts)
    py_file = base.with_suffix(".py")
    if py_file.exists():
        return [py_file]
    if base.is_dir() and (base / "__init__.py").exists():
        return list(base.glob("*.py"))
    return []


# ---------------------------------------------------------------------------
# AST helpers
# ---------------------------------------------------------------------------
def _is_type_checking_guard(node: ast.AST) -> bool:
    """Return True if node is ``if TYPE_CHECKING:``."""
    if not isinstance(node, ast.If):
        return False
    test = node.test
    if isinstance(test, ast.Name) and test.id == "TYPE_CHECKING":
        return True
    return (
        isinstance(test, ast.Attribute)
        and test.attr == "TYPE_CHECKING"
        and isinstance(test.value, ast.Name)
        and test.value.id == "typing"
    )


def _extract_import_names(node: Union[ast.Import, ast.ImportFrom]) -> list[str]:
    """Extract module names from a single Import or ImportFrom node.

    Relative imports get a dot prefix so callers can distinguish them:
    - ``from .llm import call_llm`` → ``[".llm"]``
    - ``from . import foo``         → ``[".foo"]``
    - ``from json import dumps``    → ``["json"]``
    - ``import os``                 → ``["os"]``
    """
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    # ImportFrom
    prefix = "." * node.level
    if node.module:
        return [f"{prefix}{node.module}"]
    if node.level > 0:
        return [f"{prefix}{alias.name}" for alias in node.names]
    return []


def _collect_imports(nodes: list[ast.stmt]) -> list[str]:
    """Collect imported module names from a list of AST statements.

    Descends into If/Try blocks but skips TYPE_CHECKING guards,
    FunctionDef, AsyncFunctionDef, and ClassDef bodies.
    """
    imports: list[str] = []
    for node in nodes:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports.extend(_extract_import_names(node))
        elif isinstance(node, ast.If):
            if not _is_type_checking_guard(node):
                imports.extend(_collect_imports(node.body))
                imports.extend(_collect_imports(node.orelse))
        elif isinstance(node, ast.Try):
            imports.extend(_collect_imports(node.body))
            for handler in node.handlers:
                imports.extend(_collect_imports(handler.body))
            imports.extend(_collect_imports(node.orelse))
            imports.extend(_collect_imports(node.finalbody))
        # Skip FunctionDef, AsyncFunctionDef, ClassDef — their imports are OK
    return imports


def _collect_all_imports(nodes: list[ast.stmt]) -> list[str]:
    """Collect ALL imported module names, including inside functions and classes.

    Descends into everything except TYPE_CHECKING guards. Use this to check
    that a module never uses a forbidden import, even lazily.
    """
    imports: list[str] = []
    for node in nodes:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports.extend(_extract_import_names(node))
        elif isinstance(node, ast.If):
            if not _is_type_checking_guard(node):
                imports.extend(_collect_all_imports(node.body))
                imports.extend(_collect_all_imports(node.orelse))
        elif isinstance(node, ast.Try):
            imports.extend(_collect_all_imports(node.body))
            for handler in node.handlers:
                imports.extend(_collect_all_imports(handler.body))
            imports.extend(_collect_all_imports(node.orelse))
            imports.extend(_collect_all_imports(node.finalbody))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            imports.extend(_collect_all_imports(node.body))
        elif isinstance(node, ast.ClassDef):
            imports.extend(_collect_all_imports(node.body))
    return imports


def get_module_level_imports(filepath: Path) -> list[str]:
    """Parse *filepath* and return module-level import names.

    Skips imports inside TYPE_CHECKING guards, functions, and classes.
    """
    tree = ast.parse(filepath.read_text())
    return _collect_imports(tree.body)


def get_all_imports(filepath: Path) -> list[str]:
    """Parse *filepath* and return ALL import names at every scope.

    Skips TYPE_CHECKING guards only. Use for rules that must hold even
    for lazy (function-level) imports.
    """
    tree = ast.parse(filepath.read_text())
    return _collect_all_imports(tree.body)


# ---------------------------------------------------------------------------
# Import resolution helpers
# ---------------------------------------------------------------------------
def _resolve_relative_import(import_name: str, source_path: Path) -> str:
    """Resolve a relative import to an addon-relative dotted module name."""
    if not import_name.startswith("."):
        return import_name
    level = len(import_name) - len(import_name.lstrip("."))
    module_part = import_name.lstrip(".")
    # Source file's package dirs relative to ADDON_DIR
    package_parts = list(source_path.relative_to(ADDON_DIR).parts[:-1])
    # Go up (level-1) packages
    remaining = max(0, len(package_parts) - (level - 1))
    prefix_parts = package_parts[:remaining]
    if module_part:
        return ".".join(prefix_parts + module_part.split("."))
    return ".".join(prefix_parts)


def _imports_anki(imports: list[str]) -> list[str]:
    """Return the subset of *imports* that reference aqt or anki."""
    return [m for m in imports if any(m == p or m.startswith(p + ".") for p in ANKI_PREFIXES)]


def _classify_import(resolved: str) -> Union[str, None]:
    """Return the layer module name that *resolved* belongs to, or None."""
    # Try most specific first (longest match)
    best: Union[str, None] = None
    for layer_name in ALL_LAYERS:
        if resolved == layer_name or resolved.startswith(layer_name + "."):
            if best is None or len(layer_name) > len(best):
                best = layer_name
    return best


def _imports_addon_modules(imports: list[str], forbidden: set[str], source_path: Path) -> list[str]:
    """Return imports that reference any module in *forbidden* (relative imports).

    Uses most-specific layer classification: ``settings.auto_mapping.parser``
    is classified under ``settings.auto_mapping`` (PURE), not ``settings``.
    """
    hits: list[str] = []
    for m in imports:
        if m.startswith("."):
            resolved = _resolve_relative_import(m, source_path)
            classified = _classify_import(resolved)
            if classified is not None and classified in forbidden:
                hits.append(m)
    return hits


def _get_relative_deps(filepath: Path) -> set[str]:
    """Return set of addon module names imported anywhere (relative imports only).

    Uses get_all_imports so that lazy function-level circular imports are
    detected, not just module-level ones.
    """
    imports = get_all_imports(filepath)
    deps: set[str] = set()
    for m in imports:
        if m.startswith("."):
            resolved = _resolve_relative_import(m, filepath)
            deps.add(resolved)
    return deps


def _get_module_relative_deps(module_name: str) -> set[str]:
    """Return combined relative deps for all files in a module (file or package)."""
    deps: set[str] = set()
    for path in _module_files(module_name):
        deps |= _get_relative_deps(path)
    # Remove self-references (intra-package imports)
    deps.discard(module_name)
    # Also remove sub-module references (e.g. settings.ai_tab referencing settings.fields_tab)
    deps = {d for d in deps if not d.startswith(module_name + ".")}
    return deps
