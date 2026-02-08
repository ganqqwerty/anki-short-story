"""Settings dialog — opened via the "Config" button in the add-on manager.

This module is lazily imported from __init__.py (only when the user clicks
Config).  It is never imported during tests.

The dialog is organized into three tabs, each defined in its own module:
- settings_fields_tab.py: Field mappings for note types
- settings_ai_tab.py: AI service configuration (API key, model, prompt)
- settings_params_tab.py: Story generation parameters (limit, days back)
"""

from aqt import mw
from aqt.qt import (
    QDialog,
    QDialogButtonBox,
    QTabWidget,
    QVBoxLayout,
)

from .settings_ai_tab import create_ai_services_tab, save_ai_config
from .settings_fields_tab import create_fields_tab, save_mappings
from .settings_params_tab import (
    create_params_tab,
    get_debug_logging,
    save_params_config,
)
from .settings_tweaks_tab import create_tweaks_tab, save_tweaks_config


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

        # Tab 1: Fields for the stories
        fields_tab, self._field_rows = create_fields_tab(self._config)
        tabs.addTab(fields_tab, "Fields for the stories")

        # Tab 2: AI services
        ai_tab, self._ai_widgets = create_ai_services_tab(self._config)
        tabs.addTab(ai_tab, "AI services")

        # Tab 3: Story generation params
        params_tab, self._params_widgets = create_params_tab(self._config)
        tabs.addTab(params_tab, "Story generation params")

        # Tab 4: Tweak buttons
        tweaks_tab, self._tweaks_widgets = create_tweaks_tab(self._config)
        tabs.addTab(tweaks_tab, "Tweak buttons")

        # Add tabs to main layout
        main_layout.addWidget(tabs)

        # OK / Cancel buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        main_layout.addWidget(buttons)

    def accept(self):
        """Save all settings and close the dialog."""
        import logging

        # Build complete config from all tabs
        debug = get_debug_logging(self._params_widgets)
        new_config = {
            "mappings": save_mappings(self._field_rows),
            "card_selection": save_params_config(self._params_widgets),
            "llm": save_ai_config(self._ai_widgets, self._config),
            "tweaks": save_tweaks_config(self._tweaks_widgets),
            "debug_logging": debug,
        }

        mw.addonManager.writeConfig(__name__, new_config)

        # Apply log level immediately (full effect after restart)
        root = logging.getLogger("anki_short_story")
        root.setLevel(logging.DEBUG if debug else logging.INFO)

        super().accept()
