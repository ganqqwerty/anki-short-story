"""Data types for auto-mapping results."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Union


@dataclass
class FieldMapping:
    """Successful mapping of note type fields to the three roles."""
    target_word: str
    definition: str
    target_sentence: str


@dataclass
class AutoMappingResult:
    """Result of auto-mapping for a single note type."""
    model_id: int
    model_name: str
    mapping: Union[FieldMapping, None]  # None if not language or error
    not_language: bool            # True if LLM determined this isn't a language note type
    error: Union[str, None]             # Non-None on failure
