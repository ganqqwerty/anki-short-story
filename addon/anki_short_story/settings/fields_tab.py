"""Fields mapping tab for the settings dialog.

This tab allows users to map note type fields to the three roles used by the add-on:
- Target Word
- Definition
- Sentence
"""

from typing import Union
from dataclasses import dataclass, field

from aqt import mw
from aqt.qt import (
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..db_helpers import get_all_models, get_model_fields

_NOT_MAPPED = "(not mapped)"
_ROLES = ("target_word", "definition", "target_sentence")
_ROLE_LABELS = ("Target Word:", "Definition:", "Sentence:")


@dataclass
class NoteTypeRow:
    """UI state for one note type in the fields tab."""
    model_id: int
    model_name: str
    combos: list[QComboBox] = field(default_factory=list)
    group_box: Union[QGroupBox, None] = None
    status_label: Union[QLabel, None] = None
    auto_detect_btn: Union[QPushButton, None] = None


def create_fields_tab(config: dict) -> tuple[QWidget, list[NoteTypeRow]]:
    """Create the 'Fields for the stories' tab with grouped vertical layout.

    Args:
        config: Current add-on configuration

    Returns:
        Tuple of (tab widget, rows list) where rows contains NoteTypeRow
        objects needed for saving mappings and auto-detect.
    """
    from .fields_autodetect import on_auto_detect_clicked, on_map_all_clicked

    tab = QWidget()
    layout = QVBoxLayout(tab)

    layout.addWidget(QLabel(
        "Map each Note Type's fields to the three roles "
        "used on the congrats screen.\n"
        "A Note Type is only shown if all three fields are mapped."
    ))

    # "Map all fields automatically" button
    map_all_btn = QPushButton("Map all fields automatically")
    layout.addWidget(map_all_btn)

    # Scrollable area for note type groups
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll_content = QWidget()
    scroll_layout = QVBoxLayout(scroll_content)

    # Note type groups
    mappings = config.get("mappings", {})
    note_types = get_all_models(mw.col)
    rows: list[NoteTypeRow] = []

    for nt_id, nt_name in note_types:
        try:
            field_names = get_model_fields(mw.col, nt_id)
        except KeyError:
            continue
        existing = mappings.get(str(nt_id), {})

        # Create group box for this note type
        group_box = QGroupBox(nt_name)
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

        # Auto-detect button + status label row
        btn_row = QHBoxLayout()
        auto_btn = QPushButton("Auto-detect")
        status_label = QLabel("")
        btn_row.addWidget(auto_btn)
        btn_row.addWidget(status_label)
        btn_row.addStretch()
        group_layout.addLayout(btn_row, len(_ROLES), 0, 1, 2)

        row = NoteTypeRow(
            model_id=nt_id,
            model_name=nt_name,
            combos=combos,
            group_box=group_box,
            status_label=status_label,
            auto_detect_btn=auto_btn,
        )
        rows.append(row)

        # Connect single auto-detect button
        auto_btn.clicked.connect(lambda _checked, r=row, c=config: on_auto_detect_clicked(r, c))

        # Add group box to scroll layout
        scroll_layout.addWidget(group_box)

    # Connect "Map all" button
    map_all_btn.clicked.connect(lambda _checked, r=rows, c=config: on_map_all_clicked(r, c))

    # Add stretch to push all groups to the top
    scroll_layout.addStretch()

    scroll.setWidget(scroll_content)
    layout.addWidget(scroll)

    return tab, rows


def save_mappings(rows: list[NoteTypeRow]) -> dict[str, dict[str, str]]:
    """Extract field mappings from UI widgets.

    Args:
        rows: List of NoteTypeRow from create_fields_tab()

    Returns:
        Dictionary of {model_id_str: {role: field_name}} mappings
    """
    mappings: dict[str, dict[str, str]] = {}

    for row in rows:
        values = [cb.currentText() for cb in row.combos]
        if _NOT_MAPPED in values:
            continue  # partial mapping -> omit (note type stays unconfigured)
        mappings[str(row.model_id)] = dict(zip(_ROLES, values, strict=True))

    return mappings
