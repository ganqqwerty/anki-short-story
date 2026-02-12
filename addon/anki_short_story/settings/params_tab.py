"""Story generation parameters tab for the settings dialog.

This tab allows users to configure:
- Number of words to include in the story
- How many days back to look for problematic cards
"""

import os
import subprocess
import sys

from aqt import mw
from aqt.qt import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from aqt.utils import showInfo, showWarning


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
        always_hobo_mode_cb: QCheckBox,
    ):
        self.limit_combo = limit_combo
        self.days_back_input = days_back_input
        self.show_story_on_congrats_cb = show_story_on_congrats_cb
        self.debug_logging_cb = debug_logging_cb
        self.randomize_order_cb = randomize_order_cb
        self.clickable_words_cb = clickable_words_cb
        self.always_hobo_mode_cb = always_hobo_mode_cb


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

    # Always show Hobo Mode
    always_hobo_mode_cb = QCheckBox("Always show Hobo Mode (use external LLM)")
    always_hobo_mode_cb.setChecked(config.get("always_show_hobo_mode", False))
    always_hobo_mode_cb.setToolTip(
        "Enable to always use Hobo Mode even when API key is configured. "
        "Useful if you prefer copying prompts to external LLM interfaces."
    )
    layout.addWidget(always_hobo_mode_cb)

    # Debug logging section
    debug_logging_cb = QCheckBox("Enable debug logging (requires restart)")
    debug_logging_cb.setChecked(config.get("debug_logging", False))
    layout.addWidget(debug_logging_cb)

    # Help text explaining where logs go
    addon = mw.addonManager.addonFromModule(__name__)
    addon_dir = mw.addonManager.addonsFolder(addon)
    log_file = os.path.join(addon_dir, "anki_short_story.log")

    help_text = QLabel(
        "Logs are always written to file (at DEBUG level).\n"
        "This checkbox only controls console output.\n\n"
        f"Log file location:\n{log_file}\n\n"
        "Send this file when reporting issues."
    )
    help_text.setWordWrap(True)
    help_text.setStyleSheet("QLabel { color: #666; font-size: 10pt; margin-left: 20px; }")
    layout.addWidget(help_text)

    # Buttons to access log file
    button_layout = QHBoxLayout()
    button_layout.addStretch()

    copy_path_btn = QPushButton("Copy Log Path")
    copy_path_btn.clicked.connect(lambda: _copy_log_path(log_file))
    button_layout.addWidget(copy_path_btn)

    open_folder_btn = QPushButton("Open Log Folder")
    open_folder_btn.clicked.connect(lambda: _open_log_folder(addon_dir))
    button_layout.addWidget(open_folder_btn)

    button_layout.addStretch()
    layout.addLayout(button_layout)

    widgets = ParamsWidgets(
        limit_combo,
        days_back_input,
        show_story_cb,
        debug_logging_cb,
        randomize_order_cb,
        clickable_words_cb,
        always_hobo_mode_cb,
    )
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


def get_always_show_hobo_mode(widgets: ParamsWidgets) -> bool:
    """Extract always_show_hobo_mode toggle from UI widgets."""
    return bool(widgets.always_hobo_mode_cb.isChecked())


def _copy_log_path(log_file: str) -> None:
    """Copy log file path to clipboard."""
    from aqt.qt import QApplication
    clipboard = QApplication.clipboard()
    clipboard.setText(log_file)
    showInfo(f"Log file path copied to clipboard:\n{log_file}")


def _open_log_folder(addon_dir: str) -> None:
    """Open the addon directory in Finder/Explorer."""
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", addon_dir], check=True)
        elif sys.platform == "win32":
            # Use explorer.exe to open folders on Windows
            subprocess.run(["explorer", addon_dir], check=True)
        else:  # Linux
            subprocess.run(["xdg-open", addon_dir], check=True)
    except Exception as e:
        showWarning(f"Failed to open folder: {e}")
