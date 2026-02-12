"""Modal progress dialog for batch auto-detection of field mappings.

Shows a progress bar, summary counters, and a collapsible log while LLM
calls run in a background thread.  Blocks interaction with the parent
settings dialog (modal) so the caller's widgets cannot be destroyed
mid-flight.
"""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING, Union

from aqt import mw
from aqt.qt import (
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

if TYPE_CHECKING:
    from .auto_mapping.types import AutoMappingResult
    from .fields_tab import NoteTypeRow


class AutoDetectProgressDialog(QDialog):
    """Modal dialog that runs batch auto-detect and collects results.

    Usage::

        dlg = AutoDetectProgressDialog(rows, llm_config, parent=settings_dialog)
        if dlg.exec():
            for model_id, result in dlg.results:
                apply_result(row_by_id[model_id], result)
    """

    def __init__(
        self,
        rows: list[NoteTypeRow],
        llm_config: dict,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Auto-detecting fields…")
        self.setModal(True)
        self.setMinimumWidth(420)

        self._rows = rows
        self._llm_config = llm_config
        self._stop_event = threading.Event()
        self._thread: Union[threading.Thread, None] = None

        # Counters
        self._total = len(rows)
        self._mapped = 0
        self._failed = 0
        self._skipped = 0

        # Results collected by the worker
        self.results: list[tuple[int, AutoMappingResult]] = []

        self._build_ui()
        self._start_worker()

    # ── UI ──────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Summary label
        self._summary_label = QLabel(self._summary_text())
        layout.addWidget(self._summary_label)

        # Progress bar
        self._progress = QProgressBar()
        self._progress.setRange(0, self._total)
        self._progress.setValue(0)
        layout.addWidget(self._progress)

        # Collapsible details
        self._details_box = QGroupBox("Details")
        self._details_box.setCheckable(True)
        self._details_box.setChecked(False)
        details_layout = QVBoxLayout(self._details_box)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setMaximumHeight(200)
        details_layout.addWidget(self._log)

        layout.addWidget(self._details_box)

        # Stop button
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._stop_btn = QPushButton("Stop")
        self._stop_btn.clicked.connect(self._on_stop)
        btn_row.addWidget(self._stop_btn)
        layout.addLayout(btn_row)

    def _summary_text(self) -> str:
        done = self._mapped + self._failed + self._skipped
        return (
            f"Mapped: {self._mapped} / {self._total}  |  "
            f"Failed: {self._failed}  |  "
            f"Skipped: {self._skipped}  "
            f"({done}/{self._total} done)"
        )

    def _append_log(self, text: str) -> None:
        self._log.append(text)

    # ── Worker ──────────────────────────────────────────────────────

    def _start_worker(self) -> None:
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def _worker(self) -> None:
        from .auto_mapping import auto_map_note_type

        for row in self._rows:
            if self._stop_event.is_set():
                break

            mw.taskman.run_on_main(
                lambda r=row: self._append_log(f"Detecting: {r.model_name}…")
            )

            result = auto_map_note_type(mw.col, row.model_id, self._llm_config)

            mw.taskman.run_on_main(lambda r=row, res=result: self._on_result(r, res))

        mw.taskman.run_on_main(self._on_finished)

    def _on_result(self, row: NoteTypeRow, result: AutoMappingResult) -> None:
        """Process a single result on the main thread."""
        if result.error:
            self._failed += 1
            self._append_log(f"  ✗ {row.model_name}: {result.error}")
        elif result.not_language:
            self._skipped += 1
            self._append_log(f"  — {row.model_name}: skipped (not a language note type)")
        elif result.mapping:
            self._mapped += 1
            self._append_log(f"  ✓ {row.model_name}: mapped")
            self.results.append((row.model_id, result))

        self._progress.setValue(self._mapped + self._failed + self._skipped)
        self._summary_label.setText(self._summary_text())

    def _on_finished(self) -> None:
        """Worker done — close the dialog with Accepted status."""
        self._stop_btn.setText("Close")
        self._stop_btn.clicked.disconnect(self._on_stop)
        self._stop_btn.clicked.connect(lambda: self.accept())

        if not self._stop_event.is_set():
            # Auto-close on natural completion
            self.accept()

    # ── Stop / close ────────────────────────────────────────────────

    def _on_stop(self) -> None:
        self._stop_event.set()
        self._stop_btn.setEnabled(False)
        self._stop_btn.setText("Stopping…")
        self._append_log("Stopping after current note type…")

    def closeEvent(self, event) -> None:  # noqa: N802
        """Ensure the worker thread is signalled to stop on close."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        super().closeEvent(event)
