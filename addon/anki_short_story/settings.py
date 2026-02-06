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


class SettingsDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Anki Short Story — Settings")
        self.setMinimumWidth(520)

        # load current config
        self._config = mw.addonManager.getConfig(__name__) or {}
        mappings = self._config.get("mappings", {})

        # enumerate note types once
        note_types = mw.col.models.all_names_and_ids()

        # rows[i] = (model_id: int,  combos: [QComboBox, QComboBox, QComboBox])
        self._rows: list[tuple[int, list[QComboBox]]] = []

        # ---------- layout ----------
        root = QVBoxLayout(self)

        root.addWidget(QLabel("Map each Note Type's fields to the three roles "
                              "used on the congrats screen.\n"
                              "A Note Type is only shown if all three fields are mapped."))

        # scrollable area for the per-note-type rows
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        grid = QGridLayout(content)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        grid.setColumnStretch(3, 1)

        # header row
        for col_idx, label in enumerate(_ROLE_LABELS):
            grid.addWidget(QLabel(label), 0, col_idx + 1)

        for row_idx, nt in enumerate(note_types, start=1):
            model = mw.col.models.get(nt.id)
            if model is None:
                continue
            field_names = [f["name"] for f in model["flds"]]
            existing = mappings.get(str(nt.id), {})

            # note-type name label
            grid.addWidget(QLabel(f"<b>{nt.name}</b>"), row_idx, 0)

            combos: list[QComboBox] = []
            for col_idx, role in enumerate(_ROLES):
                cb = QComboBox()
                cb.addItem(_NOT_MAPPED)
                cb.addItems(field_names)
                # pre-select from saved mapping if the field still exists
                saved_name = existing.get(role, "")
                if saved_name in field_names:
                    cb.setCurrentIndex(field_names.index(saved_name) + 1)  # +1 for sentinel
                grid.addWidget(cb, row_idx, col_idx + 1)
                combos.append(cb)

            self._rows.append((nt.id, combos))

        scroll.setWidget(content)
        root.addWidget(scroll)

        # ---------- Card Selection section ----------
        root.addWidget(QLabel("<b>Card Selection</b>"))

        root.addWidget(QLabel("Number of words to include:"))
        self._limit_combo = QComboBox()
        self._limit_combo.addItems(["5", "10", "15"])
        current_limit = str(self._config.get("card_selection", {}).get("limit", 10))
        self._limit_combo.setCurrentText(current_limit)
        root.addWidget(self._limit_combo)

        root.addWidget(QLabel("Days back (0 = today only, 1 = today + yesterday, etc.):"))
        self._days_back_input = QLineEdit()
        self._days_back_input.setText(str(self._config.get("card_selection", {}).get("days_back", 0)))
        root.addWidget(self._days_back_input)

        root.addWidget(QLabel("Deck (leave blank for all decks):"))
        self._deck_combo = QComboBox()
        self._deck_combo.addItem("(all decks)")
        for deck in mw.col.decks.all_names_and_ids():
            self._deck_combo.addItem(deck.name, deck.id)
        # Pre-select saved deck if any
        saved_deck_id = self._config.get("card_selection", {}).get("deck_id")
        if saved_deck_id:
            idx = self._deck_combo.findData(saved_deck_id)
            if idx >= 0:
                self._deck_combo.setCurrentIndex(idx)
        root.addWidget(self._deck_combo)

        # ---------- LLM section ----------
        root.addWidget(QLabel("<b>LLM Story Generation</b>"))

        root.addWidget(QLabel("Provider:"))
        self._provider_combo = QComboBox()
        self._provider_combo.addItems(["openai", "anthropic"])
        current_provider = self._config.get("llm", {}).get("provider", "openai")
        self._provider_combo.setCurrentText(current_provider)
        root.addWidget(self._provider_combo)

        root.addWidget(QLabel("API Key:"))
        self._api_key_input = QLineEdit()
        self._api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._api_key_input.setText(self._config.get("llm", {}).get("api_key", ""))
        root.addWidget(self._api_key_input)

        root.addWidget(QLabel("Model:"))
        self._model_input = QLineEdit()
        self._model_input.setText(self._config.get("llm", {}).get("model", "gpt-4o-mini"))
        root.addWidget(self._model_input)

        # Update model placeholder when provider changes
        def _update_model_placeholder():
            provider = self._provider_combo.currentText()
            if provider == "openai":
                self._model_input.setPlaceholderText("gpt-4o-mini")
            elif provider == "anthropic":
                self._model_input.setPlaceholderText("claude-3-5-sonnet-20241022")

        self._provider_combo.currentTextChanged.connect(_update_model_placeholder)
        _update_model_placeholder()  # Set initial placeholder

        root.addWidget(QLabel("Prompt Template (Jinja2):"))
        self._template_input = QPlainTextEdit()
        self._template_input.setPlainText(
            self._config.get("llm", {}).get("prompt_template", _DEFAULT_TEMPLATE)
        )
        self._template_input.setMinimumHeight(150)
        root.addWidget(self._template_input)

        # OK / Cancel
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def accept(self):
        new_mappings: dict[str, dict[str, str]] = {}
        for model_id, combos in self._rows:
            values = [cb.currentText() for cb in combos]
            if _NOT_MAPPED in values:
                continue  # partial mapping → omit (note type stays unconfigured)
            new_mappings[str(model_id)] = dict(zip(_ROLES, values, strict=True))

        selected_deck_id = self._deck_combo.currentData()

        new_config = {
            "mappings": new_mappings,
            "card_selection": {
                "limit": int(self._limit_combo.currentText()),
                "days_back": int(self._days_back_input.text() or "0"),
                "deck_id": selected_deck_id if selected_deck_id else None,
            },
            "llm": {
                "provider": self._provider_combo.currentText(),
                "api_key": self._api_key_input.text(),
                "model": self._model_input.text(),
                "prompt_template": self._template_input.toPlainText(),
                "max_tokens": self._config.get("llm", {}).get("max_tokens", 1000),
            }
        }
        mw.addonManager.writeConfig(__name__, new_config)
        super().accept()
