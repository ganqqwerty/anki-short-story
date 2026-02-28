"""Database access helpers for non-PURE layers.

This module provides safe wrappers around Anki's Collection API for:
- Model (note type) metadata
- Deck metadata
- Scheduler state

These functions allow UI and SETTINGS layers to access database information
without directly touching col.* APIs, maintaining architectural separation.

All functions in this module must:
1. Accept Collection as first parameter (dependency injection)
2. Return simple data structures (not Anki objects)
3. Handle errors gracefully
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from anki.collection import Collection
    from anki.decks import DeckId
    from anki.models import NotetypeId


def get_all_models(col: "Collection") -> list[tuple[int, str]]:
    """Get all note type IDs and names.

    Returns:
        List of (note_type_id, name) tuples sorted by name
    """
    return sorted(
        ((nt.id, nt.name) for nt in col.models.all_names_and_ids()),
        key=lambda x: x[1].lower()
    )


def get_model_fields(col: "Collection", model_id: int) -> list[str]:
    """Get field names for a note type.

    Args:
        model_id: Note type ID

    Returns:
        List of field names in display order

    Raises:
        KeyError: If model_id doesn't exist
    """
    model = col.models.get(cast("NotetypeId", model_id))
    if model is None:
        raise KeyError(f"Note type {model_id} not found")
    return [field["name"] for field in model["flds"]]


def get_all_decks(col: "Collection") -> list[tuple[int, str]]:
    """Get all deck IDs and names.

    Returns:
        List of (deck_id, name) tuples sorted by name
    """
    return sorted(
        ((deck.id, deck.name) for deck in col.decks.all_names_and_ids()),
        key=lambda x: x[1].lower()
    )


def get_current_deck_id(col: "Collection") -> int:
    """Get the currently selected deck ID.

    Returns:
        Deck ID (int)
    """
    return cast(int, col.decks.get_current_id())


def get_deck_name(col: "Collection", deck_id: int | None) -> str:
    """Get deck name by ID.

    Args:
        col: Anki collection
        deck_id: Deck ID (None = return "All Decks")

    Returns:
        Deck name or "All Decks" if deck_id is None
    """
    if deck_id is None:
        return "All Decks"
    return col.decks.name(cast("DeckId", deck_id))


def is_review_session_finished(col: "Collection") -> bool:
    """Check if the current review session is complete.

    A review session is "finished" when:
    - No more cards are due for review today
    - User has reviewed all scheduled cards

    This wraps the private Anki API `sched._is_finished()` to isolate
    private API usage to the PURE layer.

    Returns:
        True if session is complete, False otherwise
    """
    # Wraps private API - only place in codebase that should use it.
    # Confirmed working in Anki 25.09 (Python 3.13). If this breaks after
    # an upgrade, check anki/scheduler/*.py for a public equivalent.
    return col.sched._is_finished()
