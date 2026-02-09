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
        show_story_on_congrats_cb: QCheckBox,
        debug_logging_cb: QCheckBox,
        randomize_order_cb: QCheckBox,
        clickable_words_cb: QCheckBox,
    ):
        self.limit_combo = limit_combo
        self.days_back_input = days_back_input
        self.show_story_on_congrats_cb = show_story_on_congrats_cb
        self.debug_logging_cb = debug_logging_cb
        self.randomize_order_cb = randomize_order_cb
        self.clickable_words_cb = clickable_words_cb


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

    # Show story dialog on congrats
    show_story_cb = QCheckBox("Show story dialog when review session ends")
    show_story_cb.setChecked(config.get("show_story_on_congrats", True))
    layout.addWidget(show_story_cb)

    # Randomize word order
    randomize_order_cb = QCheckBox("Send words in random order")
    randomize_order_cb.setChecked(config.get("card_selection", {}).get("randomize_order", False))
    layout.addWidget(randomize_order_cb)

    # Clickable words in story
    clickable_words_cb = QCheckBox("Make vocabulary words clickable in story")
    clickable_words_cb.setChecked(config.get("clickable_words_in_story", True))
    layout.addWidget(clickable_words_cb)

    # Debug logging
    debug_logging_cb = QCheckBox("Enable debug logging (requires restart)")
    debug_logging_cb.setChecked(config.get("debug_logging", False))
    layout.addWidget(debug_logging_cb)

    widgets = ParamsWidgets(limit_combo, days_back_input, show_story_cb, debug_logging_cb, randomize_order_cb, clickable_words_cb)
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
        "randomize_order": bool(widgets.randomize_order_cb.isChecked()),
    }


def get_show_story_on_congrats(widgets: ParamsWidgets) -> bool:
    """Extract show_story_on_congrats toggle from UI widgets."""
    return bool(widgets.show_story_on_congrats_cb.isChecked())


def get_debug_logging(widgets: ParamsWidgets) -> bool:
    """Extract debug_logging toggle from UI widgets."""
    return bool(widgets.debug_logging_cb.isChecked())


def get_clickable_words_in_story(widgets: ParamsWidgets) -> bool:
    """Extract clickable_words_in_story toggle from UI widgets."""
    return bool(widgets.clickable_words_cb.isChecked())
