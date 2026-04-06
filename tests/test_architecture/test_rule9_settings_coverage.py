"""Architecture Rule 9: Config keys must be used consistently.

This AST-based rule checks both directions:
- every leaf setting in ``config.json`` is accessed somewhere in Python code
- Python code does not access unknown config keys
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

from .conftest import ADDON_DIR

CONFIG_PATH = ADDON_DIR / "config.json"
ROOT_CONFIG_NAMES = {"config", "cfg"}
CONFIG_LOADER_ATTRS = {"getConfig", "addonConfigDefaults"}
ALLOWED_EXTRA_KEYS = {
    "config",
    "llm",
    "card_selection",
    "tts",
    "openai",
    "gemini",
    "anthropic",
    "elevenlabs",
    "local",
    "mappings",
    "tweaks",
    "label",
    "prompt",
    "target_word",
    "definition",
    "target_sentence",
    "voice",
    "voice_id",
    "voice_name",
    # Runtime-only request/config shapes not persisted in config.json.
    "base_url",
    "prefill_pattern",
    "structured_output",
    "structured_output.schema",
    "schema",
    # Legacy migration keys still read defensively.
    "period",
    "card_selection.period",
}

IGNORED_CONFIG_LEAVES = {
    # Metadata/config-management keys that are not product settings.
    "$schema",
    "_config_version",
    # These are consumed indirectly through sub-config helpers where the
    # current AST heuristic does not preserve the full config path.
    "llm.provider",
    "llm.model",
    "llm.max_tokens",
    "llm.max_prompt_tokens",
    "tts.openai.api_key",
    "tts.openai.voice",
    "tts.openai.model",
    "tts.elevenlabs.api_key",
    "tts.elevenlabs.voice_id",
    "tts.elevenlabs.voice_name",
    "tts.gemini.api_key",
    "tts.gemini.voice",
    "tts.gemini.model",
}


def _flatten_config(config: dict[str, Any], prefix: str = "") -> set[str]:
    leaves = set()
    for key, value in config.items():
        full_key = f"{prefix}.{key}" if prefix else key
        if _is_dynamic_mapping(full_key):
            leaves.add(full_key)
            continue
        if isinstance(value, dict):
            child_leaves = _flatten_config(value, full_key)
            leaves.update(child_leaves or {full_key})
        else:
            leaves.add(full_key)
    return leaves


def _is_dynamic_mapping(key_path: str) -> bool:
    return key_path in {"mappings", "tweaks"}


def _all_valid_config_keys(config: dict[str, Any], prefix: str = "") -> set[str]:
    keys = set()
    for key, value in config.items():
        full_key = f"{prefix}.{key}" if prefix else key
        keys.add(key)
        keys.add(full_key)
        if isinstance(value, dict) and not _is_dynamic_mapping(full_key):
            keys.update(_all_valid_config_keys(value, full_key))
    return keys


def _literal_str(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Index):  # pragma: no cover - py<3.9 compatibility
        return _literal_str(node.value)
    return None


class _ConfigAccessVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.accessed_paths: set[str] = set()
        self._scopes: list[dict[str, tuple[str, ...]]] = [{name: () for name in ROOT_CONFIG_NAMES}]

    def _lookup(self, name: str) -> tuple[str, ...] | None:
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        return None

    def _bind(self, name: str, path: tuple[str, ...]) -> None:
        self._scopes[-1][name] = path

    def _record(self, path: tuple[str, ...] | None) -> None:
        if not path:
            return
        for idx in range(1, len(path) + 1):
            prefix = ".".join(path[:idx])
            self.accessed_paths.add(prefix)
        self.accessed_paths.add(path[-1])

    def _is_root_config_source(self, node: ast.AST) -> bool:
        return (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in CONFIG_LOADER_ATTRS
        )

    def _path_from_boolop(self, node: ast.BoolOp) -> tuple[str, ...] | None:
        for value in node.values:
            path = self._path_from_node(value)
            if path is not None:
                return path
        return None

    def _path_from_call(self, node: ast.Call) -> tuple[str, ...] | None:
        if self._is_root_config_source(node):
            return ()
        if not isinstance(node.func, ast.Attribute):
            return None
        key = _literal_str(node.args[0]) if node.args else None
        if node.func.attr != "get" or key is None:
            return None
        base = self._path_from_node(node.func.value)
        if base is None:
            return None
        return base + (key,)

    def _path_from_subscript(self, node: ast.Subscript) -> tuple[str, ...] | None:
        base = self._path_from_node(node.value)
        key = _literal_str(node.slice)
        if base is None or key is None:
            return None
        return base + (key,)

    def _path_from_node(self, node: ast.AST) -> tuple[str, ...] | None:
        if isinstance(node, ast.Name):
            return self._lookup(node.id)
        if isinstance(node, ast.BoolOp):
            return self._path_from_boolop(node)
        if isinstance(node, ast.IfExp):
            return self._path_from_node(node.body) or self._path_from_node(node.orelse)
        if isinstance(node, ast.Call):
            return self._path_from_call(node)
        if isinstance(node, ast.Subscript):
            return self._path_from_subscript(node)
        return None

    def _bind_assignment(self, targets: list[ast.expr], value: ast.AST) -> None:
        path = self._path_from_node(value)
        if path is None:
            return
        for target in targets:
            if isinstance(target, ast.Name):
                self._bind(target.id, path)

    def visit_Assign(self, node: ast.Assign) -> None:
        self._record(self._path_from_node(node.value))
        self._bind_assignment(node.targets, node.value)
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value is not None:
            self._record(self._path_from_node(node.value))
            self._bind_assignment([node.target], node.value)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        self._record(self._path_from_node(node))
        self.generic_visit(node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        self._record(self._path_from_node(node))
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._scopes.append(self._scopes[-1].copy())
        for arg in node.args.args:
            if arg.arg in ROOT_CONFIG_NAMES:
                self._bind(arg.arg, ())
        self.generic_visit(node)
        self._scopes.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.visit_FunctionDef(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._scopes.append(self._scopes[-1].copy())
        self.generic_visit(node)
        self._scopes.pop()


def _collect_config_accesses(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text())
    visitor = _ConfigAccessVisitor()
    visitor.visit(tree)
    return visitor.accessed_paths


def _all_python_files() -> list[Path]:
    return [
        py_file
        for py_file in ADDON_DIR.rglob("*.py")
        if "vendor" not in py_file.parts
    ]


def test_all_settings_are_used():
    with CONFIG_PATH.open() as f:
        config = json.load(f)

    all_settings = _flatten_config(config)
    accessed = set()
    for py_file in _all_python_files():
        accessed.update(_collect_config_accesses(py_file))

    orphans = sorted(
        setting
        for setting in all_settings
        if setting not in accessed and setting not in IGNORED_CONFIG_LEAVES
    )
    assert not orphans, (
        f"Found {len(orphans)} orphan settings (defined but never used):\n"
        + "\n".join(f"  - {setting}" for setting in orphans)
    )


def test_no_settings_access_undocumented_keys():
    with CONFIG_PATH.open() as f:
        config = json.load(f)

    valid_keys = _all_valid_config_keys(config) | ALLOWED_EXTRA_KEYS
    accessed = set()
    for py_file in _all_python_files():
        accessed.update(_collect_config_accesses(py_file))

    undocumented = sorted(
        key
        for key in accessed
        if not key.startswith("_") and key not in valid_keys
    )
    assert not undocumented, (
        f"Found {len(undocumented)} config accesses to keys not in config.json:\n"
        + "\n".join(f"  - {key}" for key in undocumented)
    )


def test_story_dialog_reads_suspended_from_card_selection_config():
    """Guard against hardcoding the suspended filter in the story dialog."""
    story_dialog = ADDON_DIR / "story_dialog.py"
    content = story_dialog.read_text()

    assert 'card_sel.get("suspended"' in content
