"""Settings dialog — opened via the "Config" button in the add-on manager.

This module is lazily imported from __init__.py (only when the user clicks
Config).  It is never imported during tests.
"""

from aqt import mw
from aqt.qt import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

_NOT_MAPPED = "(not mapped)"
_ROLES = ("target_word", "definition", "target_sentence")
_ROLE_LABELS = ("Target Word:", "Definition:", "Sentence:")
_DEFAULT_TEMPLATE = """Please create a short story with the words I need to learn in German.
I will give you a list of words, and in brackets, there will be a context in which I encountered them.
The separator is |||.
Here is the list:
{% for card in cards %}{{ card.word }} ({{ card.sentence }}){% if not loop.last %} ||| {% endif %}{% endfor %}"""


def _create_fields_tab(config: dict) -> tuple[QWidget, list[tuple[int, list[QComboBox]]]]:
    """Create the 'Fields for the stories' tab.

    Args:
        config: Current add-on configuration

    Returns:
        Tuple of (tab widget, rows list) where rows contains (model_id, combos)
        needed for saving mappings in accept()
    """
    tab = QWidget()
    layout = QVBoxLayout(tab)

    layout.addWidget(QLabel(
        "Map each Note Type's fields to the three roles "
        "used on the congrats screen.\n"
        "A Note Type is only shown if all three fields are mapped."
    ))

    # Scrollable area for note type rows
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    content = QWidget()
    grid = QGridLayout(content)
    grid.setColumnStretch(1, 1)
    grid.setColumnStretch(2, 1)
    grid.setColumnStretch(3, 1)

    # Header row
    for col_idx, label in enumerate(_ROLE_LABELS):
        grid.addWidget(QLabel(label), 0, col_idx + 1)

    # Note type rows
    mappings = config.get("mappings", {})
    note_types = mw.col.models.all_names_and_ids()
    rows: list[tuple[int, list[QComboBox]]] = []

    for row_idx, nt in enumerate(note_types, start=1):
        model = mw.col.models.get(nt.id)
        if model is None:
            continue

        field_names = [f["name"] for f in model["flds"]]
        existing = mappings.get(str(nt.id), {})

        # Note type name label
        grid.addWidget(QLabel(f"<b>{nt.name}</b>"), row_idx, 0)

        # Field mapping combos
        combos: list[QComboBox] = []
        for col_idx, role in enumerate(_ROLES):
            cb = QComboBox()
            cb.addItem(_NOT_MAPPED)
            cb.addItems(field_names)

            # Pre-select from saved mapping if the field still exists
            saved_name = existing.get(role, "")
            if saved_name in field_names:
                cb.setCurrentIndex(field_names.index(saved_name) + 1)  # +1 for sentinel

            grid.addWidget(cb, row_idx, col_idx + 1)
            combos.append(cb)

        rows.append((nt.id, combos))

    scroll.setWidget(content)
    layout.addWidget(scroll)

    return tab, rows


def _create_ai_services_tab(config: dict) -> tuple[QWidget, dict[str, QLineEdit | QPlainTextEdit]]:
    """Create the 'AI services' tab.

    Args:
        config: Current add-on configuration

    Returns:
        Tuple of (tab widget, widgets dict) containing api_key_input,
        model_input, and template_input
    """
    tab = QWidget()
    layout = QVBoxLayout(tab)

    # API Key
    layout.addWidget(QLabel("OpenAI API Key:"))
    api_key_input = QLineEdit()
    api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
    api_key_input.setText(config.get("llm", {}).get("api_key", ""))
    layout.addWidget(api_key_input)

    # Model
    layout.addWidget(QLabel("Model:"))
    model_input = QLineEdit()
    model_input.setText(config.get("llm", {}).get("model", "gpt-4o-mini"))
    layout.addWidget(model_input)

    # Prompt Template
    layout.addWidget(QLabel("Prompt Template (Jinja2):"))
    template_input = QPlainTextEdit()
    template_input.setPlainText(
        config.get("llm", {}).get("prompt_template", _DEFAULT_TEMPLATE)
    )
    template_input.setMinimumHeight(150)
    layout.addWidget(template_input)

    widgets = {
        "api_key_input": api_key_input,
        "model_input": model_input,
        "template_input": template_input,
    }

    return tab, widgets


def _create_params_tab(config: dict) -> tuple[QWidget, dict[str, QComboBox | QLineEdit]]:
    """Create the 'Story generation params' tab.

    Args:
        config: Current add-on configuration

    Returns:
        Tuple of (tab widget, widgets dict) containing limit_combo and
        days_back_input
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

    widgets = {
        "limit_combo": limit_combo,
        "days_back_input": days_back_input,
    }

    return tab, widgets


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
        fields_tab, self._rows = _create_fields_tab(self._config)
        tabs.addTab(fields_tab, "Fields for the stories")

        # Tab 2: AI services
        ai_tab, ai_widgets = _create_ai_services_tab(self._config)
        self._api_key_input = ai_widgets["api_key_input"]
        self._model_input = ai_widgets["model_input"]
        self._template_input = ai_widgets["template_input"]
        tabs.addTab(ai_tab, "AI services")

        # Tab 3: Story generation params
        params_tab, params_widgets = _create_params_tab(self._config)
        self._limit_combo = params_widgets["limit_combo"]
        self._days_back_input = params_widgets["days_back_input"]
        tabs.addTab(params_tab, "Story generation params")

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
        # Build mappings from field tab
        new_mappings: dict[str, dict[str, str]] = {}
        for model_id, combos in self._rows:
            values = [cb.currentText() for cb in combos]
            if _NOT_MAPPED in values:
                continue  # partial mapping → omit (note type stays unconfigured)
            new_mappings[str(model_id)] = dict(zip(_ROLES, values, strict=True))

        # Build complete config
        new_config = {
            "mappings": new_mappings,
            "card_selection": {
                "limit": int(self._limit_combo.currentText()),
                "days_back": int(self._days_back_input.text() or "0"),
            },
            "llm": {
                "provider": "openai",
                "api_key": self._api_key_input.text(),
                "model": self._model_input.text(),
                "prompt_template": self._template_input.toPlainText(),
                "max_tokens": self._config.get("llm", {}).get("max_tokens", 1000),
            }
        }

        mw.addonManager.writeConfig(__name__, new_config)
        super().accept()
