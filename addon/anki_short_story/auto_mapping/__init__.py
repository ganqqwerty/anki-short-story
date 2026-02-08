"""Automatic field mapping via LLM — detects which note type fields
correspond to target_word, definition, and target_sentence.

Pure package: no aqt/anki imports at module level.
"""

from .mapper import auto_map_all_note_types, auto_map_note_type
from .types import AutoMappingResult, FieldMapping

__all__ = ["auto_map_note_type", "auto_map_all_note_types", "FieldMapping", "AutoMappingResult"]
