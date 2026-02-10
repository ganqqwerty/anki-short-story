"""Rule 3 — Settings tab modules: only import from aqt/anki, other settings, or PURE layer."""

from .conftest import (
    ALL_LAYERS,
    PURE_MODULES,
    SETTINGS_MODULES,
    SETTINGS_TAB_MODULES,
    _imports_addon_modules,
    _module_files,
    get_module_level_imports,
)

ALLOWED_ADDON = SETTINGS_MODULES | SETTINGS_TAB_MODULES | PURE_MODULES


class TestSettingsTabsSelfContained:
    """Settings tab modules must not import UI/BRIDGE/ENTRY_POINT modules (can import PURE/SETTINGS)."""

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_module_level_imports(path)
            forbidden = ALL_LAYERS - ALLOWED_ADDON
            bad = _imports_addon_modules(imports, forbidden, path)
            assert bad == [], (
                f"{path.name} imports non-settings addon modules: {bad}"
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
