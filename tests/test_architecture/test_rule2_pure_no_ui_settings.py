"""Rule 2 — Pure + bridge modules: no imports from UI or settings."""

from .conftest import (
    ENTRY_POINT,
    SETTINGS_MODULES,
    SETTINGS_TAB_MODULES,
    UI_MODULES,
    _imports_addon_modules,
    _module_files,
    get_module_level_imports,
)


class TestPureModulesNoDependencyOnUI:
    """Pure and bridge modules must not import from UI or settings modules."""

    FORBIDDEN = UI_MODULES | SETTINGS_MODULES | SETTINGS_TAB_MODULES | ENTRY_POINT

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_module_level_imports(path)
            bad = _imports_addon_modules(imports, self.FORBIDDEN, path)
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
        self._check("settings.auto_mapping")

    def test_prompt_validator(self) -> None:
        self._check("prompt_validator")

    def test_prompt_enhancer(self) -> None:
        self._check("prompt_enhancer")

    def test_tts(self) -> None:
        self._check("tts")

    def test_card_strategies(self) -> None:
        self._check("card_strategies")

    def test_config_migration(self) -> None:
        self._check("config_migration")

    def test_bridge_handler(self) -> None:
        self._check("bridge_handler")
