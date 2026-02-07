"""Fields mapping tab for the settings dialog.

This tab allows users to map note type fields to the three roles used by the add-on:
- Target Word
- Definition
- Sentence
"""

from aqt import mw
from aqt.qt import (
    QComboBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

_NOT_MAPPED = "(not mapped)"
_ROLES = ("target_word", "definition", "target_sentence")
_ROLE_LABELS = ("Target Word:", "Definition:", "Sentence:")


def create_fields_tab(config: dict) -> tuple[QWidget, list[tuple[int, list[QComboBox]]]]:
    """Create the 'Fields for the stories' tab with grouped vertical layout.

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

    # Scrollable area for note type groups
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll_content = QWidget()
    scroll_layout = QVBoxLayout(scroll_content)

    # Note type groups
    mappings = config.get("mappings", {})
    note_types = mw.col.models.all_names_and_ids()
    rows: list[tuple[int, list[QComboBox]]] = []

    for nt in note_types:
        model = mw.col.models.get(nt.id)
        if model is None:
            continue

        field_names = [f["name"] for f in model["flds"]]
        existing = mappings.get(str(nt.id), {})

        # Create group box for this note type
        group_box = QGroupBox(nt.name)
        group_layout = QGridLayout(group_box)

        # Field mapping rows (label + dropdown)
        combos: list[QComboBox] = []
        for row_idx, (role, label) in enumerate(zip(_ROLES, _ROLE_LABELS, strict=True)):
            # Label
            group_layout.addWidget(QLabel(label), row_idx, 0)

            # Dropdown
            cb = QComboBox()
            cb.addItem(_NOT_MAPPED)
            cb.addItems(field_names)

            # Pre-select from saved mapping if the field still exists
            saved_name = existing.get(role, "")
            if saved_name in field_names:
                cb.setCurrentIndex(field_names.index(saved_name) + 1)  # +1 for sentinel

            group_layout.addWidget(cb, row_idx, 1)
            combos.append(cb)

        rows.append((nt.id, combos))

        # Add group box to scroll layout
        scroll_layout.addWidget(group_box)

    # Add stretch to push all groups to the top
    scroll_layout.addStretch()

    scroll.setWidget(scroll_content)
    layout.addWidget(scroll)

    return tab, rows


def save_mappings(rows: list[tuple[int, list[QComboBox]]]) -> dict[str, dict[str, str]]:
    """Extract field mappings from UI widgets.

    Args:
        rows: List of (model_id, combos) tuples from create_fields_tab()

    Returns:
        Dictionary of {model_id_str: {role: field_name}} mappings
    """
    mappings: dict[str, dict[str, str]] = {}

    for model_id, combos in rows:
        values = [cb.currentText() for cb in combos]
        if _NOT_MAPPED in values:
            continue  # partial mapping → omit (note type stays unconfigured)
        mappings[str(model_id)] = dict(zip(_ROLES, values, strict=True))

    return mappings
