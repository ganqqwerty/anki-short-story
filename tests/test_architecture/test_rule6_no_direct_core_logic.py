"""Rule 6 — UI + bridge + settings tabs must not import core logic (llm, prompt).

Checks ALL imports (including function-level), not just module-level.
"""

from .conftest import (
    CORE_LOGIC_MODULES,
    _imports_addon_modules,
    _module_files,
    get_all_imports,
)


class TestNoDirectCoreLogicAccess:
    """UI, bridge, and settings tab modules must not import llm or prompt — even lazily.

    Business logic (LLM calls, prompt rendering) must go through service modules
    (story_service, settings.auto_mapping).
    """

    def _check(self, module_name: str) -> None:
        for path in _module_files(module_name):
            imports = get_all_imports(path)
            bad = _imports_addon_modules(imports, CORE_LOGIC_MODULES, path)
            assert bad == [], (
                f"{path.name} imports core logic modules directly: {bad}. "
                f"Use story_service or auto_mapping instead."
            )

    def test_congrats_page(self) -> None:
        self._check("congrats_page")

    def test_reviewer_menu(self) -> None:
        self._check("reviewer_menu")

    def test_story_dialog(self) -> None:
        self._check("story_dialog")

    def test_deck_browser_menu(self) -> None:
        self._check("deck_browser_menu")

    def test_story_dialog_commands(self) -> None:
        self._check("story_dialog_commands")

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
