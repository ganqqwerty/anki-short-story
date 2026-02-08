"""Story generation parameters tab for the settings dialog.

This tab allows users to configure:
- Number of words to include in the story
- How many days back to look for problematic cards
"""

from aqt.qt import (
    QCheckBox,
    QComboBox,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)


class ParamsWidgets:
    """Container for story generation parameters tab widgets."""

    def __init__(
        self,
        limit_combo: QComboBox,
        days_back_input: QLineEdit,
        debug_logging_cb: QCheckBox,
    ):
        self.limit_combo = limit_combo
        self.days_back_input = days_back_input
        self.debug_logging_cb = debug_logging_cb


def create_params_tab(config: dict) -> tuple[QWidget, ParamsWidgets]:
    """Create the 'Story generation params' tab.

    Args:
        config: Current add-on configuration

    Returns:
        Tuple of (tab widget, ParamsWidgets instance)
    """
    tab = QWidget()
    layout = QVBoxLayout(tab)

    # Number of words
    layout.addWidget(QLabel("Number of words to include:"))
    limit_combo = QComboBox()
    limit_combo.addItems(["5", "10", "15"])
    current_limit = str(config.get("card_selection", {}).get("limit", 10))
    limit_combo.setCurrentText(current_limit)
    layout.addWidget(limit_combo)

    # Days back
    layout.addWidget(QLabel("Days back (0 = today only, 1 = today + yesterday, etc.):"))
    days_back_input = QLineEdit()
    days_back_input.setText(str(config.get("card_selection", {}).get("days_back", 0)))
    layout.addWidget(days_back_input)

    # Debug logging
    debug_logging_cb = QCheckBox("Enable debug logging (requires restart)")
    debug_logging_cb.setChecked(config.get("debug_logging", False))
    layout.addWidget(debug_logging_cb)

    widgets = ParamsWidgets(limit_combo, days_back_input, debug_logging_cb)
    return tab, widgets


def save_params_config(widgets: ParamsWidgets) -> dict:
    """Extract story generation parameters from UI widgets.

    Args:
        widgets: ParamsWidgets instance from create_params_tab()

    Returns:
        Dictionary with card_selection configuration
    """
    return {
        "limit": int(widgets.limit_combo.currentText()),
        "days_back": int(widgets.days_back_input.text() or "0"),
    }


def get_debug_logging(widgets: ParamsWidgets) -> bool:
    """Extract debug_logging toggle from UI widgets."""
    return bool(widgets.debug_logging_cb.isChecked())
