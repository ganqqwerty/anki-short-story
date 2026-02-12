"""Tweak buttons tab for the settings dialog.

This tab allows users to manage the tweak buttons that appear after story
generation. Each tweak has a label (button text) and a prompt (sent to LLM).
"""

from dataclasses import dataclass, field
from typing import Union

from aqt.qt import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    qconnect,
)

DEFAULT_TWEAKS: list[dict[str, str]] = [
    {"label": "Shorter story", "prompt": "Please make the story shorter while keeping all the target words."},
    {"label": "Longer story", "prompt": "Please make the story longer, adding more detail while keeping all the target words."},
    {"label": "More natural language", "prompt": "Please rewrite the story using more natural, everyday language while keeping all the target words."},
    {"label": "Easier story", "prompt": "Please simplify the story to use easier vocabulary and simpler grammar while keeping all the target words."},
    {"label": "Make it a dialog", "prompt": "Please rewrite the story as a dialog between characters while keeping all the target words."},
    {"label": "More interesting plot", "prompt": "Please rewrite the story with a more interesting and engaging plot while keeping all the target words."},
    {"label": "More action", "prompt": "Please rewrite the story with more action and excitement while keeping all the target words."},
]


@dataclass
class TweakRow:
    """Widget references for a single tweak row."""
    group: QGroupBox
    label_input: QLineEdit
    prompt_input: QPlainTextEdit
    idea_btn: Union[QPushButton, None] = None
    status_label: Union[QLabel, None] = None


@dataclass
class TweaksWidgets:
    """Container for the tweaks tab state."""
    layout: QVBoxLayout
    config: dict = field(default_factory=dict)
    rows: list[TweakRow] = field(default_factory=list)


def _add_tweak_row(
    widgets: TweaksWidgets,
    label: str = "",
    prompt: str = "",
) -> None:
    """Add a tweak row to the layout."""
    row_index = len(widgets.rows)

    group = QGroupBox(f"Tweak {row_index + 1}")
    group_layout = QVBoxLayout(group)

    # Label input
    group_layout.addWidget(QLabel("Button label:"))
    label_input = QLineEdit()
    label_input.setText(label)
    group_layout.addWidget(label_input)

    # Prompt input
    group_layout.addWidget(QLabel("Prompt:"))
    prompt_input = QPlainTextEdit()
    prompt_input.setPlainText(prompt)
    prompt_input.setMaximumHeight(60)
    group_layout.addWidget(prompt_input)

    # Idea button row
    idea_row = QHBoxLayout()
    idea_btn = QPushButton("Give me an idea")
    status_label = QLabel("")
    idea_row.addWidget(idea_btn)
    idea_row.addWidget(status_label)
    idea_row.addStretch()
    group_layout.addLayout(idea_row)

    row = TweakRow(
        group=group, label_input=label_input, prompt_input=prompt_input,
        idea_btn=idea_btn, status_label=status_label,
    )

    qconnect(idea_btn.clicked, lambda _=None, r=row: _on_suggest_tweak(r, widgets))

    # Remove button
    remove_btn = QPushButton("Remove")
    qconnect(remove_btn.clicked, lambda _=None, r=row: _remove_tweak_row(widgets, r))
    group_layout.addWidget(remove_btn)

    widgets.rows.append(row)

    # Insert before the buttons at the bottom (last item is the button bar)
    widgets.layout.insertWidget(widgets.layout.count() - 1, group)


def _remove_tweak_row(widgets: TweaksWidgets, row: TweakRow) -> None:
    """Remove a tweak row from the layout."""
    if row in widgets.rows:
        widgets.rows.remove(row)
        row.group.setParent(None)
        row.group.deleteLater()


def _restore_defaults(widgets: TweaksWidgets) -> None:
    """Remove all rows and re-add defaults from config.json."""
    from aqt import mw

    for row in widgets.rows:
        row.group.setParent(None)
        row.group.deleteLater()
    widgets.rows.clear()

    tweaks = DEFAULT_TWEAKS
    addon = mw.addonManager.addonFromModule(__name__)
    defaults = mw.addonManager.addonConfigDefaults(addon)
    if defaults is not None:
        tweaks = defaults.get("tweaks", DEFAULT_TWEAKS)

    for tweak in tweaks:
        _add_tweak_row(widgets, tweak["label"], tweak["prompt"])


def _on_suggest_tweak(row: TweakRow, widgets: TweaksWidgets) -> None:
    """Handle 'Give me an idea' button click for a tweak row (threaded LLM call)."""
    import threading

    from aqt import mw

    assert row.status_label is not None
    assert row.idea_btn is not None

    llm_config = widgets.config.get("llm", {})
    if not llm_config.get("api_key"):
        row.status_label.setText("Error: API key not configured")
        row.status_label.setStyleSheet("color: red")
        return

    existing_tweaks = [r.label_input.text().strip() for r in widgets.rows if r.label_input.text().strip()]
    status_label = row.status_label
    idea_btn = row.idea_btn
    idea_btn.setEnabled(False)
    status_label.setStyleSheet("color: gray")
    status_label.setText("Thinking...")

    def _worker() -> None:
        from ..prompt_enhancer import suggest_tweak
        label, prompt, error = suggest_tweak(existing_tweaks, llm_config)

        def _finish() -> None:
            if error:
                status_label.setStyleSheet("color: red")
                status_label.setText(error)
            else:
                row.label_input.setText(label)
                row.prompt_input.setPlainText(prompt)
                status_label.setStyleSheet("color: green")
                status_label.setText("Idea applied")
            idea_btn.setEnabled(True)

        mw.taskman.run_on_main(_finish)

    threading.Thread(target=_worker, daemon=True).start()


def create_tweaks_tab(config: dict) -> tuple[QWidget, TweaksWidgets]:
    """Create the 'Tweak buttons' tab.

    Args:
        config: Current add-on configuration

    Returns:
        Tuple of (tab widget, TweaksWidgets instance)
    """
    # Outer widget with scroll area
    tab = QWidget()
    tab_layout = QVBoxLayout(tab)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    tab_layout.addWidget(scroll)

    # Inner scrollable content
    inner = QWidget()
    inner_layout = QVBoxLayout(inner)

    # Button bar at the bottom (added first so _add_tweak_row can insertWidget before it)
    btn_bar = QWidget()
    btn_layout = QHBoxLayout(btn_bar)
    btn_layout.setContentsMargins(0, 0, 0, 0)

    add_btn = QPushButton("Add Tweak")
    restore_btn = QPushButton("Restore Defaults")
    btn_layout.addWidget(add_btn)
    btn_layout.addWidget(restore_btn)
    btn_layout.addStretch()

    inner_layout.addWidget(btn_bar)

    scroll.setWidget(inner)

    widgets = TweaksWidgets(layout=inner_layout, config=config)

    # Populate from config
    tweaks = config.get("tweaks", DEFAULT_TWEAKS)
    for tweak in tweaks:
        _add_tweak_row(widgets, tweak.get("label", ""), tweak.get("prompt", ""))

    # Connect buttons
    qconnect(add_btn.clicked, lambda: _add_tweak_row(widgets))
    qconnect(restore_btn.clicked, lambda: _restore_defaults(widgets))

    return tab, widgets


def save_tweaks_config(widgets: TweaksWidgets) -> list[dict[str, str]]:
    """Extract tweak list from UI widgets.

    Args:
        widgets: TweaksWidgets instance from create_tweaks_tab()

    Returns:
        List of tweak dicts with label and prompt keys.
        Rows with empty labels are skipped.
    """
    tweaks: list[dict[str, str]] = []
    for row in widgets.rows:
        label = row.label_input.text().strip()
        if not label:
            continue
        tweaks.append({
            "label": label,
            "prompt": row.prompt_input.toPlainText().strip(),
        })
    return tweaks
