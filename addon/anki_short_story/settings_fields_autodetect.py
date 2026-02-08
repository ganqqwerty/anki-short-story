"""Auto-detect handlers for the fields mapping tab.

Handles single and batch auto-detect button clicks, applying LLM results
to the note type dropdowns. Lazy-imports auto_mapping inside function bodies
(Rule 3 compliance).
"""

import threading

from aqt import mw
from aqt.qt import QComboBox

from .settings_fields_tab import _NOT_MAPPED, NoteTypeRow


def has_complete_mapping(row: NoteTypeRow) -> bool:
    """Check if all 3 dropdowns have non-default values."""
    return all(cb.currentText() != _NOT_MAPPED for cb in row.combos)


def _set_combo_value(combo: QComboBox, value: str) -> None:
    """Set a QComboBox to a specific value by searching its items."""
    index = combo.findText(value)
    if index >= 0:
        combo.setCurrentIndex(index)


def apply_result(row: NoteTypeRow, result) -> None:
    """Apply an AutoMappingResult to a note type's dropdowns.

    Args:
        row: The NoteTypeRow to update
        result: AutoMappingResult from auto_mapping module
    """
    assert row.status_label is not None

    if result.error:
        row.status_label.setText(f"Error: {result.error}")
        return

    if result.not_language:
        row.status_label.setText("Skipped — not a language note type")
        return

    if result.mapping:
        _set_combo_value(row.combos[0], result.mapping.target_word)
        _set_combo_value(row.combos[1], result.mapping.definition)
        _set_combo_value(row.combos[2], result.mapping.target_sentence)
        row.status_label.setText("Fields detected")


def set_buttons_enabled(rows: list[NoteTypeRow], enabled: bool) -> None:
    """Enable or disable all auto-detect buttons."""
    for row in rows:
        if row.auto_detect_btn is not None:
            row.auto_detect_btn.setEnabled(enabled)


def _finish_single(row: NoteTypeRow, result) -> None:
    """Apply result and re-enable button (runs on main thread)."""
    apply_result(row, result)
    assert row.auto_detect_btn is not None
    row.auto_detect_btn.setEnabled(True)


def on_auto_detect_clicked(row: NoteTypeRow, config: dict) -> None:
    """Handle single auto-detect button click."""
    from .auto_mapping import auto_map_note_type

    llm_config = config.get("llm", {})
    assert row.status_label is not None
    assert row.auto_detect_btn is not None
    if not llm_config.get("api_key"):
        row.status_label.setText("Error: API key not configured")
        return

    row.auto_detect_btn.setEnabled(False)
    row.status_label.setText("Detecting...")

    def _worker():
        result = auto_map_note_type(mw.col, row.model_id, llm_config)
        mw.taskman.run_on_main(lambda: _finish_single(row, result))

    threading.Thread(target=_worker, daemon=True).start()


def on_map_all_clicked(rows: list[NoteTypeRow], config: dict) -> None:
    """Handle 'Map all fields automatically' button click.

    Opens a modal progress dialog that runs LLM calls in a background
    thread.  Results are applied to the row widgets only after the dialog
    closes, so there is no risk of updating destroyed Qt widgets.
    """
    from .settings_autodetect_dialog import AutoDetectProgressDialog

    llm_config = config.get("llm", {})
    if not llm_config.get("api_key"):
        for row in rows:
            if row.status_label is not None:
                row.status_label.setText("Error: API key not configured")
        return

    # Only process rows that don't already have complete mappings
    to_process = [r for r in rows if not has_complete_mapping(r)]
    if not to_process:
        return

    # Build a lookup so we can find the right row for each result
    row_by_model: dict[int, NoteTypeRow] = {r.model_id: r for r in rows}

    assert rows[0].group_box is not None
    dlg = AutoDetectProgressDialog(to_process, llm_config, parent=rows[0].group_box.window())
    dlg.exec()

    # Apply results on the main thread — widgets are guaranteed alive
    for model_id, result in dlg.results:
        matched_row = row_by_model.get(model_id)
        if matched_row is not None:
            apply_result(matched_row, result)
