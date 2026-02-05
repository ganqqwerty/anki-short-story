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
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

_NOT_MAPPED = "(not mapped)"
_ROLES = ("target_word", "definition", "target_sentence")
_ROLE_LABELS = ("Target Word:", "Definition:", "Sentence:")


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

        mw.addonManager.writeConfig(__name__, {"mappings": new_mappings})
        super().accept()
