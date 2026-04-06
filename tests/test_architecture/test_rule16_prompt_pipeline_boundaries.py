"""Rule 16 — Prompt pipeline boundaries stay explicit and enforceable."""

from __future__ import annotations

import json
from pathlib import Path

from anki_short_story.prompt_pipeline.template_contract import (
    FORBIDDEN_TEMPLATE_REFERENCES,
)

from .conftest import ADDON_DIR, _resolve_relative_import, get_all_imports

ANNOTATED_POSTPROCESS_MODULES = {
    "annotated_parsing",
    "annotated_validation",
    "card_linker",
}
ALLOWED_ANNOTATED_IMPORTERS = {"prompt_pipeline.annotated_mode"}
ALLOWED_ROOT_PROMPT_IMPORTERS = {"prompt_pipeline.core"}
ALLOWED_STRUCTURED_OUTPUT_MARKER_MODULES = {
    "llm",
    "prompt_pipeline.annotated_mode",
    "story_service",
}
STRUCTURED_OUTPUT_MARKERS = (
    '"structured_output"',
    "BEGIN_SELECTED_CARDS_JSON",
    "END_SELECTED_CARDS_JSON",
)
DEPRECATED_PROMPT_SNIPPETS = (
    "{% for card",
    "{{ cards",
    "{{ card.",
    "cards_block",
)


def _iter_production_python_files() -> list[Path]:
    return sorted(
        path
        for path in ADDON_DIR.rglob("*.py")
        if "vendor" not in path.parts and "__pycache__" not in path.parts
    )


def _module_name_for(path: Path) -> str:
    relative = path.relative_to(ADDON_DIR)
    if relative.name == "__init__.py":
        parts = relative.parts[:-1]
    else:
        parts = relative.with_suffix("").parts
    return ".".join(parts)


def test_only_annotated_mode_imports_annotated_postprocess_modules() -> None:
    """Annotated parsing/validation/linking stay inside the annotated plugin."""
    violations: list[str] = []

    for path in _iter_production_python_files():
        module_name = _module_name_for(path)
        imports = get_all_imports(path)
        resolved = [_resolve_relative_import(name, path) for name in imports if name.startswith(".")]
        hits = sorted(name for name in resolved if name in ANNOTATED_POSTPROCESS_MODULES)
        if hits and module_name not in ALLOWED_ANNOTATED_IMPORTERS:
            violations.append(f"{module_name} imports {hits}")

    assert violations == [], (
        "Only prompt_pipeline.annotated_mode may import annotated parsing/validation/linking modules. "
        f"Violations: {violations}"
    )


def test_only_prompt_pipeline_core_imports_root_prompt_module() -> None:
    """All instruction-template rendering must flow through prompt_pipeline.core."""
    violations: list[str] = []

    for path in _iter_production_python_files():
        module_name = _module_name_for(path)
        imports = get_all_imports(path)
        resolved = [_resolve_relative_import(name, path) for name in imports if name.startswith(".")]
        if "prompt" in resolved and module_name not in ALLOWED_ROOT_PROMPT_IMPORTERS:
            violations.append(module_name)

    assert violations == [], (
        "Only prompt_pipeline.core may import the root prompt module. "
        f"Violations: {sorted(violations)}"
    )


def test_default_prompt_config_has_no_deprecated_card_template_references() -> None:
    """The shipped default prompt must follow the instruction-only contract."""
    config_path = ADDON_DIR / "config.json"
    config = json.loads(config_path.read_text())
    prompt_template = config["llm"]["prompt_template"]

    hits = [snippet for snippet in DEPRECATED_PROMPT_SNIPPETS if snippet in prompt_template]
    assert hits == [], (
        "The default prompt template must not use deprecated card-template references. "
        f"Found: {hits}"
    )


def test_template_contract_forbidden_names_are_locked() -> None:
    """The instruction-only contract must keep forbidding legacy card bindings."""
    assert {"cards", "card", "cards_block"} <= set(FORBIDDEN_TEMPLATE_REFERENCES)


def test_only_allowed_modules_reference_structured_output_markers() -> None:
    """Structured-output assembly markers stay in llm transport or annotated mode only."""
    violations: list[str] = []

    for path in _iter_production_python_files():
        module_name = _module_name_for(path)
        text = path.read_text()
        if any(marker in text for marker in STRUCTURED_OUTPUT_MARKERS):
            if module_name not in ALLOWED_STRUCTURED_OUTPUT_MARKER_MODULES:
                violations.append(module_name)

    assert violations == [], (
        "Structured-output assembly markers must stay confined to llm, story_service, "
        f"or prompt_pipeline.annotated_mode. Violations: {sorted(violations)}"
    )
