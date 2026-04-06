"""Normal-mode prompt plugin."""

from __future__ import annotations


def prepare_template(template: str) -> tuple[str, list[str]]:
    """Normal mode uses the template exactly as authored."""
    return template, []


def build_suffix(
    card_data: list[dict] | None = None,
    target_language: str = "",
    translation_language: str = "",
) -> tuple[str, list[str]]:
    """Normal mode has no extra suffix."""
    del card_data, target_language, translation_language
    return "", []
