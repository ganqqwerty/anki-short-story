"""Rule 7 — Settings tabs must not import UI modules at any scope."""

from .conftest import (
    UI_MODULES,
    _imports_addon_modules,
    _module_files,
    get_all_imports,
)


class TestSettingsTabsNoUIImports:
    """Settings tab modules must not import UI modules, even lazily."""

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_all_imports(path)
            bad = _imports_addon_modules(imports, UI_MODULES, path)
            assert bad == [], (
                f"{path.name} imports UI modules (even lazily): {bad}"
            )

    def test_ai_tab(self) -> None:
        self._check("settings.ai_tab")

    def test_fields_tab(self) -> None:
        self._check("settings.fields_tab")

    def test_fields_autodetect(self) -> None:
        self._check("settings.fields_autodetect")

    def test_autodetect_dialog(self) -> None:
        self._check("settings.autodetect_dialog")

    def test_params_tab(self) -> None:
        self._check("settings.params_tab")

    def test_tweaks_tab(self) -> None:
        self._check("settings.tweaks_tab")

    def test_tts_tab(self) -> None:
        self._check("settings.tts_tab")

    def test_prompt_tab(self) -> None:
        self._check("settings.prompt_tab")
