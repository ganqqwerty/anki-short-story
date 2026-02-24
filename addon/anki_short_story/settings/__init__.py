"""Settings dialog — opened via the "Config" button in the add-on manager.

This module is lazily imported from __init__.py (only when the user clicks
Config).  It is never imported during tests.

The dialog is organized into five tabs, each defined in its own module:
- fields_tab.py: Field mappings for note types
- ai_tab.py: AI service configuration (API key, model, prompt)
- tts_tab.py: Text-to-Speech configuration (provider, voice, test)
- params_tab.py: Story generation parameters (limit, days back)
- tweaks_tab.py: Tweak button configuration
"""

from aqt import mw
from aqt.qt import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
    Qt,
    QTabWidget,
    QVBoxLayout,
)

from .. import __version__
from .ai_tab import create_ai_services_tab, save_ai_config
from .fields_tab import create_fields_tab, save_mappings
from .params_tab import (
    create_params_tab,
    get_always_show_hobo_mode,
    get_clickable_words_in_story,
    get_debug_logging,
    get_show_story_on_congrats,
    save_params_config,
)
from .prompt_tab import create_prompt_tab, save_prompt_config
from .tts_tab import create_tts_tab, save_tts_config
from .tweaks_tab import create_tweaks_tab, save_tweaks_config


def _on_reset_all(dialog: QDialog) -> None:
    """Reset all settings to shipped defaults (config.json).

    Loads defaults via addonConfigDefaults, asks for confirmation,
    then writes defaults and closes the dialog.
    """
    addon = mw.addonManager.addonFromModule(__name__)
    defaults = mw.addonManager.addonConfigDefaults(addon)
    if defaults is None:
        QMessageBox.warning(
            dialog,
            "Reset Failed",
            "Could not load default settings (config.json not found).",
        )
        return

    result = QMessageBox.warning(
        dialog,
        "Reset All Settings",
        "This will reset <b>all</b> settings to their defaults:\n\n"
        "• API keys (OpenAI, Gemini, Anthropic, TTS)\n"
        "• Field mappings for all note types\n"
        "• Prompt template\n"
        "• TTS configuration\n"
        "• Tweak buttons\n"
        "• Story generation parameters\n\n"
        "This cannot be undone. Continue?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    if result != QMessageBox.StandardButton.Yes:
        return

    mw.addonManager.writeConfig(addon, defaults)
    dialog.reject()


class SettingsDialog(QDialog):
    """Settings dialog with three tabs: field mappings, AI services, and parameters."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Anki Short Story — Settings")
        self.setMinimumWidth(600)

        # Load current config
        self._config = mw.addonManager.getConfig(__name__) or {}

        # Create main layout
        main_layout = QVBoxLayout(self)

        # Create tab widget
        tabs = QTabWidget()

        # Tab 1: AI services (moved to first position)
        ai_tab, self._ai_widgets = create_ai_services_tab(self._config)
        tabs.addTab(ai_tab, "AI services")

        # Tab 2: Prompt builder (template + variables)
        self._prompt_tab = create_prompt_tab(self._config)
        tabs.addTab(self._prompt_tab, "Prompt")

        # Tab 3: Fields for the stories
        fields_tab, self._field_rows = create_fields_tab(self._config)
        tabs.addTab(fields_tab, "Fields for the stories")

        # Tab 4: Text-to-Speech
        tts_tab, self._tts_widgets = create_tts_tab(self._config)
        tabs.addTab(tts_tab, "Text-to-Speech")

        # Tab 5: Story generation params
        params_tab, self._params_widgets = create_params_tab(self._config)
        tabs.addTab(params_tab, "Story generation params")

        # Tab 6: Tweak buttons
        tweaks_tab, self._tweaks_widgets = create_tweaks_tab(self._config)
        tabs.addTab(tweaks_tab, "Tweak buttons")

        # Add tabs to main layout
        main_layout.addWidget(tabs)

        # OK / Cancel / Reset buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.RestoreDefaults
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        reset_btn = buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults)
        assert reset_btn is not None
        reset_btn.setText("Reset All Settings")
        reset_btn.clicked.connect(lambda: _on_reset_all(self))

        main_layout.addWidget(buttons)

        version_label = QLabel(f"v{__version__}")
        version_label.setStyleSheet("color: gray; font-size: 11px;")
        version_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        main_layout.addWidget(version_label)

    def accept(self):
        """Save all settings and close the dialog."""
        import logging

        # Build complete config from all tabs
        debug = get_debug_logging(self._params_widgets)
        prompt_state = save_prompt_config()

        # Merge prompt tab state into llm config and top-level config
        llm_config = save_ai_config(self._ai_widgets, self._config)
        if prompt_state.get("template"):
            llm_config["prompt_template"] = prompt_state["template"]

        new_config = {
            "_config_version": self._config.get("_config_version", 0),
            "mappings": save_mappings(self._field_rows),
            "card_selection": save_params_config(self._params_widgets),
            "llm": llm_config,
            "tts": save_tts_config(self._tts_widgets),
            "tweaks": save_tweaks_config(self._tweaks_widgets),
            "prompt_variables": prompt_state.get("variables", self._config.get("prompt_variables", [])),
            "show_story_on_congrats": get_show_story_on_congrats(self._params_widgets),
            "always_show_hobo_mode": get_always_show_hobo_mode(self._params_widgets),
            "clickable_words_in_story": get_clickable_words_in_story(self._params_widgets),
            "debug_logging": debug,
        }

        mw.addonManager.writeConfig(__name__, new_config)

        # Apply log level immediately (full effect after restart)
        root = logging.getLogger("anki_short_story")
        root.setLevel(logging.DEBUG if debug else logging.INFO)

        super().accept()
