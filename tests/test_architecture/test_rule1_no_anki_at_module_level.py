"""Rule 1 — Pure modules: no aqt/anki at module level.

TYPE_CHECKING guards and function-level imports are allowed.
"""

from .conftest import (
    PURE_MODULES,
    _imports_anki,
    _module_files,
    get_module_level_imports,
)


class TestPureModulesNoAnkiImports:
    """Pure logic and bridge modules must not import aqt/anki at module level."""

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

    def test_db_helpers(self) -> None:
        self._check("db_helpers")

    def test_hobo_mode(self) -> None:
        self._check("hobo_mode")

    def test_errors(self) -> None:
        self._check("errors")

    def test__version(self) -> None:
        self._check("_version")

    def test_story_initial_state(self) -> None:
        self._check("story_initial_state")

    def test_annotated_schema(self) -> None:
        self._check("annotated_schema")

    def test_annotated_parsing(self) -> None:
        self._check("annotated_parsing")

    def test_card_linker(self) -> None:
        self._check("card_linker")

    def test_annotated_validation(self) -> None:
        self._check("annotated_validation")

    def test_prompt_pipeline(self) -> None:
        self._check("prompt_pipeline")

    def test_prompt_pipeline_types(self) -> None:
        self._check("prompt_pipeline.types")

    def test_prompt_pipeline_xml_cards(self) -> None:
        self._check("prompt_pipeline.xml_cards")

    def test_prompt_pipeline_template_contract(self) -> None:
        self._check("prompt_pipeline.template_contract")

    def test_prompt_pipeline_core(self) -> None:
        self._check("prompt_pipeline.core")

    def test_prompt_pipeline_normal_mode(self) -> None:
        self._check("prompt_pipeline.normal_mode")

    def test_prompt_pipeline_annotated_mode(self) -> None:
        self._check("prompt_pipeline.annotated_mode")


def test_all_pure_modules_covered() -> None:
    """Ensure the test class covers every pure module."""
    test_cls = TestPureModulesNoAnkiImports
    tested = {
        name.removeprefix("test_")
        for name in dir(test_cls)
        if name.startswith("test_")
    }
    expected = PURE_MODULES
    # Map layer names to test method names (dots → underscores)
    expected_test_names = set()
    for m in expected:
        expected_test_names.add(m.replace("settings.", "").replace(".", "_"))
    assert tested == expected_test_names, f"Missing tests: {expected_test_names - tested}"
