"""Architecture boundary tests — enforced via AST analysis.

These tests ensure that module layering conventions are maintained automatically.
They parse source files with Python's ast module to classify imports by location
(module-level, TYPE_CHECKING, function-level) and verify that architectural rules
are not violated.

Rules enforced:
1. Pure + bridge modules: no aqt/anki imports at module level
2. Pure + bridge modules: no imports from UI or settings modules
3. Settings tab modules: no imports from non-settings addon modules
4. All modules: no circular dependencies
5. Every .py file must be classified into a layer
6. UI + bridge modules: no imports from core logic modules (llm, prompt) at any level
7. Settings tabs: no imports from UI modules at any scope (including lazy)
8. Pure modules: no imports from bridge modules at any scope (including lazy)
"""

import ast
from pathlib import Path

import pytest

ADDON_DIR = Path(__file__).parent.parent / "addon" / "anki_short_story"

# ---------------------------------------------------------------------------
# Layer definitions — every .py file must appear in exactly one set
# ---------------------------------------------------------------------------
PURE_MODULES = {"llm", "prompt", "templates", "story_service", "problematic_cards", "auto_mapping", "prompt_validator", "prompt_enhancer"}
BRIDGE_MODULES = {"bridge_handler"}
UI_MODULES = {"congrats_page", "reviewer_menu"}
SETTINGS_MODULES = {"settings"}
SETTINGS_TAB_MODULES = {
    "settings_ai_tab",
    "settings_fields_tab",
    "settings_fields_autodetect",
    "settings_autodetect_dialog",
    "settings_params_tab",
    "settings_tweaks_tab",
}
ENTRY_POINT = {"__init__"}

ALL_LAYERS = (
    PURE_MODULES
    | BRIDGE_MODULES
    | UI_MODULES
    | SETTINGS_MODULES
    | SETTINGS_TAB_MODULES
    | ENTRY_POINT
)

# Core logic modules — must only be accessed via the service layer (story_service)
CORE_LOGIC_MODULES = {"llm", "prompt"}


# ---------------------------------------------------------------------------
# Module resolution — handles both single .py files and packages
# ---------------------------------------------------------------------------
def _module_files(module_name: str) -> list[Path]:
    """Return all .py files for a module (single file or package)."""
    py_file = ADDON_DIR / f"{module_name}.py"
    if py_file.exists():
        return [py_file]
    pkg_dir = ADDON_DIR / module_name
    if pkg_dir.is_dir() and (pkg_dir / "__init__.py").exists():
        return list(pkg_dir.glob("*.py"))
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


def _extract_import_names(node: ast.Import | ast.ImportFrom) -> list[str]:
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


def _relative_to_absolute(name: str) -> str:
    """Convert a relative import name like ``.llm`` to ``llm``."""
    return name.lstrip(".")


# ---------------------------------------------------------------------------
# Helpers shared across tests
# ---------------------------------------------------------------------------
ANKI_PREFIXES = ("aqt", "anki")


def _imports_anki(imports: list[str]) -> list[str]:
    """Return the subset of *imports* that reference aqt or anki."""
    return [m for m in imports if any(m == p or m.startswith(p + ".") for p in ANKI_PREFIXES)]


def _imports_addon_modules(imports: list[str], forbidden: set[str]) -> list[str]:
    """Return imports that reference any module in *forbidden* (relative imports)."""
    hits: list[str] = []
    for m in imports:
        if m.startswith("."):
            base = _relative_to_absolute(m).split(".")[0]
            if base in forbidden:
                hits.append(m)
    return hits


def _get_relative_deps(filepath: Path) -> set[str]:
    """Return set of addon module names imported at module level (relative imports only)."""
    imports = get_module_level_imports(filepath)
    deps: set[str] = set()
    for m in imports:
        if m.startswith("."):
            base = _relative_to_absolute(m).split(".")[0]
            deps.add(base)
    return deps


def _get_module_relative_deps(module_name: str) -> set[str]:
    """Return combined relative deps for all files in a module (file or package)."""
    deps: set[str] = set()
    for path in _module_files(module_name):
        deps |= _get_relative_deps(path)
    # Remove self-references (intra-package imports)
    deps.discard(module_name)
    return deps


# ---------------------------------------------------------------------------
# Rule 1 — Pure + bridge modules: no aqt/anki at module level
# ---------------------------------------------------------------------------
class TestPureModulesNoAnkiImports:
    """Pure logic and bridge modules must not import aqt/anki at module level.

    TYPE_CHECKING guards and function-level imports are allowed.
    """

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_module_level_imports(path)
            anki_imports = _imports_anki(imports)
            assert anki_imports == [], (
                f"{path.name} has forbidden module-level aqt/anki imports: {anki_imports}"
            )

    def test_llm(self) -> None:
        self._check("llm")

    def test_prompt(self) -> None:
        self._check("prompt")

    def test_templates(self) -> None:
        self._check("templates")

    def test_story_service(self) -> None:
        self._check("story_service")

    def test_problematic_cards(self) -> None:
        self._check("problematic_cards")

    def test_auto_mapping(self) -> None:
        self._check("auto_mapping")

    def test_prompt_validator(self) -> None:
        self._check("prompt_validator")

    def test_prompt_enhancer(self) -> None:
        self._check("prompt_enhancer")

    def test_bridge_handler(self) -> None:
        self._check("bridge_handler")


# ---------------------------------------------------------------------------
# Rule 2 — Pure + bridge modules: no imports from UI or settings
# ---------------------------------------------------------------------------
class TestPureModulesNoDependencyOnUI:
    """Pure and bridge modules must not import from UI or settings modules."""

    FORBIDDEN = UI_MODULES | SETTINGS_MODULES | SETTINGS_TAB_MODULES | ENTRY_POINT

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_module_level_imports(path)
            bad = _imports_addon_modules(imports, self.FORBIDDEN)
            assert bad == [], (
                f"{path.name} imports UI/settings modules: {bad}"
            )

    def test_llm(self) -> None:
        self._check("llm")

    def test_prompt(self) -> None:
        self._check("prompt")

    def test_templates(self) -> None:
        self._check("templates")

    def test_story_service(self) -> None:
        self._check("story_service")

    def test_problematic_cards(self) -> None:
        self._check("problematic_cards")

    def test_auto_mapping(self) -> None:
        self._check("auto_mapping")

    def test_prompt_validator(self) -> None:
        self._check("prompt_validator")

    def test_prompt_enhancer(self) -> None:
        self._check("prompt_enhancer")

    def test_bridge_handler(self) -> None:
        self._check("bridge_handler")


# ---------------------------------------------------------------------------
# Rule 3 — Settings tab modules: only import from aqt/anki or other settings
# ---------------------------------------------------------------------------
class TestSettingsTabsSelfContained:
    """Settings tab modules must not import non-settings addon modules."""

    ALLOWED_ADDON = SETTINGS_MODULES | SETTINGS_TAB_MODULES

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_module_level_imports(path)
            forbidden = ALL_LAYERS - self.ALLOWED_ADDON
            bad = _imports_addon_modules(imports, forbidden)
            assert bad == [], (
                f"{path.name} imports non-settings addon modules: {bad}"
            )

    def test_settings_ai_tab(self) -> None:
        self._check("settings_ai_tab")

    def test_settings_fields_tab(self) -> None:
        self._check("settings_fields_tab")

    def test_settings_fields_autodetect(self) -> None:
        self._check("settings_fields_autodetect")

    def test_settings_autodetect_dialog(self) -> None:
        self._check("settings_autodetect_dialog")

    def test_settings_params_tab(self) -> None:
        self._check("settings_params_tab")

    def test_settings_tweaks_tab(self) -> None:
        self._check("settings_tweaks_tab")


# ---------------------------------------------------------------------------
# Rule 4 — No circular dependencies (relative imports only)
# ---------------------------------------------------------------------------
def _build_dep_graph() -> dict[str, set[str]]:
    """Build adjacency list of module-level relative imports."""
    graph: dict[str, set[str]] = {}
    for name in ALL_LAYERS:
        graph[name] = _get_module_relative_deps(name)
    return graph


def _find_cycle(graph: dict[str, set[str]]) -> list[str] | None:
    """DFS cycle detection. Returns cycle path or None."""
    WHITE, GRAY, BLACK = 0, 1, 2
    color: dict[str, int] = {n: WHITE for n in graph}
    path: list[str] = []

    def dfs(node: str) -> list[str] | None:
        color[node] = GRAY
        path.append(node)
        for neighbor in graph.get(node, set()):
            if neighbor not in color:
                continue
            if color[neighbor] == GRAY:
                cycle_start = path.index(neighbor)
                return path[cycle_start:] + [neighbor]
            if color[neighbor] == WHITE:
                result = dfs(neighbor)
                if result is not None:
                    return result
        path.pop()
        color[node] = BLACK
        return None

    for node in graph:
        if color[node] == WHITE:
            cycle = dfs(node)
            if cycle is not None:
                return cycle
    return None


class TestNoCycles:
    """Build a dependency graph from relative imports and detect cycles via DFS."""

    def test_no_circular_dependencies(self) -> None:
        graph = _build_dep_graph()
        cycle = _find_cycle(graph)
        if cycle is not None:
            pytest.fail(f"Circular dependency: {' → '.join(cycle)}")


# ---------------------------------------------------------------------------
# Rule 6 — UI + bridge + settings tabs must not import core logic (llm, prompt)
# ---------------------------------------------------------------------------
class TestNoDirectCoreLogicAccess:
    """UI, bridge, and settings tab modules must not import llm or prompt — even lazily.

    Business logic (LLM calls, prompt rendering) must go through service modules
    (story_service, auto_mapping). This prevents duplication and keeps business
    logic out of Anki integration code.

    Checks ALL imports (including function-level), not just module-level.
    """

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_all_imports(path)
            bad = _imports_addon_modules(imports, CORE_LOGIC_MODULES)
            assert bad == [], (
                f"{path.name} imports core logic modules directly: {bad}. "
                f"Use story_service or auto_mapping instead."
            )

    def test_congrats_page(self) -> None:
        self._check("congrats_page")

    def test_reviewer_menu(self) -> None:
        self._check("reviewer_menu")

    def test_bridge_handler(self) -> None:
        self._check("bridge_handler")

    def test_settings_fields_tab(self) -> None:
        self._check("settings_fields_tab")

    def test_settings_fields_autodetect(self) -> None:
        self._check("settings_fields_autodetect")

    def test_settings_autodetect_dialog(self) -> None:
        self._check("settings_autodetect_dialog")

    def test_settings_ai_tab(self) -> None:
        self._check("settings_ai_tab")

    def test_settings_params_tab(self) -> None:
        self._check("settings_params_tab")

    def test_settings_tweaks_tab(self) -> None:
        self._check("settings_tweaks_tab")


# ---------------------------------------------------------------------------
# Rule 5 — Every .py file must be classified
# ---------------------------------------------------------------------------
class TestAllModulesClassified:
    """Every .py file in the addon package must appear in a layer set."""

    def test_completeness(self) -> None:
        # Collect top-level .py files (stem) and package directories
        all_modules: set[str] = set()
        for p in ADDON_DIR.glob("*.py"):
            if p.stem != "__pycache__":
                all_modules.add(p.stem)
        for p in ADDON_DIR.iterdir():
            if p.is_dir() and (p / "__init__.py").exists() and p.name != "__pycache__":
                all_modules.add(p.name)
        unclassified = all_modules - ALL_LAYERS
        assert unclassified == set(), (
            f"Unclassified modules found — add them to a layer in test_architecture.py: "
            f"{sorted(unclassified)}"
        )


# ---------------------------------------------------------------------------
# Rule 7 — Settings tabs must not import UI modules at any scope
# ---------------------------------------------------------------------------
class TestSettingsTabsNoUIImports:
    """Settings tab modules must not import UI modules, even lazily."""

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_all_imports(path)
            bad = _imports_addon_modules(imports, UI_MODULES)
            assert bad == [], (
                f"{path.name} imports UI modules (even lazily): {bad}"
            )

    def test_settings_ai_tab(self) -> None:
        self._check("settings_ai_tab")

    def test_settings_fields_tab(self) -> None:
        self._check("settings_fields_tab")

    def test_settings_fields_autodetect(self) -> None:
        self._check("settings_fields_autodetect")

    def test_settings_autodetect_dialog(self) -> None:
        self._check("settings_autodetect_dialog")

    def test_settings_params_tab(self) -> None:
        self._check("settings_params_tab")

    def test_settings_tweaks_tab(self) -> None:
        self._check("settings_tweaks_tab")


# ---------------------------------------------------------------------------
# Rule 8 — Pure modules must not import bridge modules at any scope
# ---------------------------------------------------------------------------
class TestPureModulesNoBridgeImports:
    """Pure modules must not import bridge modules, even lazily."""

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_all_imports(path)
            bad = _imports_addon_modules(imports, BRIDGE_MODULES)
            assert bad == [], (
                f"{path.name} imports bridge modules (even lazily): {bad}"
            )

    def test_llm(self) -> None:
        self._check("llm")

    def test_prompt(self) -> None:
        self._check("prompt")

    def test_templates(self) -> None:
        self._check("templates")

    def test_story_service(self) -> None:
        self._check("story_service")

    def test_problematic_cards(self) -> None:
        self._check("problematic_cards")

    def test_auto_mapping(self) -> None:
        self._check("auto_mapping")

    def test_prompt_validator(self) -> None:
        self._check("prompt_validator")

    def test_prompt_enhancer(self) -> None:
        self._check("prompt_enhancer")
