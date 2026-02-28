"""Sample card fetching for auto-mapping."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, cast

from ...problematic_cards import strip_html

if TYPE_CHECKING:
    from anki.collection import Collection
    from anki.notes import NoteId

logger = logging.getLogger(__name__)

FIELD_CAP = 100


def cap(text: str) -> str:
    """Truncate text to FIELD_CAP characters."""
    return text[:FIELD_CAP] if len(text) > FIELD_CAP else text


def fetch_sample_cards(
    col: Collection,
    model_id: int,
    field_names: list[str],
    limit: int = 2,
) -> list[dict[str, str]]:
    """Fetch sample cards for a note type, returning field name-value dicts.

    Each field value is HTML-stripped and capped at FIELD_CAP characters.
    Returns an empty list if no notes exist for this model.
    """
    logger.debug("fetch_sample_cards: model_id=%s, limit=%d", model_id, limit)
    assert col.db is not None
    rows: list[tuple[int]] = col.db.all(  # type: ignore[assignment]
        "SELECT id FROM notes WHERE mid = ? LIMIT ?", model_id, limit
    )
    if not rows:
        logger.debug("fetch_sample_cards: no notes found")
        return []

    from anki.errors import NotFoundError

    samples: list[dict[str, str]] = []
    for (nid,) in rows:
        try:
            note = col.get_note(cast("NoteId", nid))
        except NotFoundError:
            logger.debug("note %s not found (deleted?)", nid)
            continue
        except Exception as e:
            logger.warning("unexpected error fetching note %s: %s", nid, e)
            continue
        card: dict[str, str] = {}
        for i, name in enumerate(field_names):
            if i < len(note.fields):
                card[name] = cap(strip_html(note.fields[i]))
            else:
                card[name] = ""
        samples.append(card)

    logger.debug("fetch_sample_cards: %d samples fetched", len(samples))
    return samples
