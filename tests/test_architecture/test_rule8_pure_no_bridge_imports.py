"""Rule 8 — Pure modules must not import bridge modules at any scope."""

from .conftest import (
    BRIDGE_MODULES,
    _imports_addon_modules,
    _module_files,
    get_all_imports,
)


class TestPureModulesNoBridgeImports:
    """Pure modules must not import bridge modules, even lazily."""

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_all_imports(path)
            bad = _imports_addon_modules(imports, BRIDGE_MODULES, path)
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
        self._check("settings.auto_mapping")

    def test_prompt_validator(self) -> None:
        self._check("prompt_validator")

    def test_prompt_enhancer(self) -> None:
        self._check("prompt_enhancer")

    def test_card_strategies(self) -> None:
        self._check("card_strategies")

    def test_config_migration(self) -> None:
        self._check("config_migration")

    def test_tts(self) -> None:
        self._check("tts")
