"""Card selection strategies — multiple algorithms for finding problematic cards.

Pure data module: no HTML rendering, no UI dependencies.
Supports both SQL-based strategies (fail counts) and FSRS-based strategies
(difficulty, stability, retrievability).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Union, cast

if TYPE_CHECKING:
    from anki.cards import CardId
    from anki.collection import Collection
    from anki.decks import DeckId

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Strategy constants
# ---------------------------------------------------------------------------
STRATEGY_MOST_FAILS = "most_fails"
STRATEGY_MOST_FAILS_HARDS = "most_fails_hards"
STRATEGY_HARDEST = "hardest"
STRATEGY_FRAGILE = "fragile"
STRATEGY_FORGOTTEN = "forgotten"

SQL_STRATEGIES = {STRATEGY_MOST_FAILS, STRATEGY_MOST_FAILS_HARDS}
FSRS_STRATEGIES = {STRATEGY_HARDEST, STRATEGY_FRAGILE, STRATEGY_FORGOTTEN}
ALL_STRATEGIES = SQL_STRATEGIES | FSRS_STRATEGIES

# ---------------------------------------------------------------------------
# Suspended filter values
# ---------------------------------------------------------------------------
SUSPENDED_EXCLUDE = "exclude"
SUSPENDED_INCLUDE = "include"
SUSPENDED_ONLY = "only"

# ---------------------------------------------------------------------------
# SQL clause constants
# ---------------------------------------------------------------------------
_DECK_FILTER_CLAUSE = "AND cards.did = ?"


def is_fsrs_enabled(col: Collection, deck_id: Union[int, None]) -> bool:
    """Check whether FSRS is enabled for the given deck."""
    if deck_id is None:
        return False
    try:
        configs = col.decks.get_deck_configs_for_update(cast("DeckId", deck_id))
        return bool(configs.fsrs)
    except Exception:
        logger.debug("is_fsrs_enabled: failed to check FSRS for deck %s", deck_id)
        return False


# ---------------------------------------------------------------------------
# SQL helpers
# ---------------------------------------------------------------------------

def _build_suspended_clause(suspended: str) -> str:
    """Return SQL fragment for suspended card filtering."""
    if suspended == SUSPENDED_EXCLUDE:
        return "AND cards.queue != -1"
    if suspended == SUSPENDED_ONLY:
        return "AND cards.queue = -1"
    return ""  # include — no filter


def _score_by_sql(
    col: Collection,
    strategy: str,
    limit: int,
    days_back: int,
    suspended: str,
    deck_id: Union[int, None],
) -> list[tuple[int, str]]:
    """Run SQL-based strategy, returning [(card_id, metric_display), ...]."""
    cutoff_seconds = col.sched.day_cutoff - 86400 * (days_back + 1)
    today_start_ms = cutoff_seconds * 1000

    # Ease filter depends on strategy
    if strategy == STRATEGY_MOST_FAILS_HARDS:
        ease_clause = "AND r.ease IN (1, 2)"
    else:
        ease_clause = "AND r.ease = 1"

    suspended_clause = _build_suspended_clause(suspended)

    # Build deck filter — must JOIN cards for both deck and suspended filtering
    deck_clause = ""
    params: list[int] = [today_start_ms]
    if deck_id is not None:
        deck_clause = _DECK_FILTER_CLAUSE
        params.append(deck_id)

    sql = f"""
        SELECT r.cid, CAST(count(*) AS TEXT) as metric
        FROM revlog r
        JOIN cards ON cards.id = r.cid
        WHERE r.id > ?
          {ease_clause}
          AND r.type != 4
          {suspended_clause}
          {deck_clause}
        GROUP BY r.cid
        ORDER BY count(*) DESC
        LIMIT {limit}
    """

    assert col.db is not None
    rows: list[tuple[int, str]] = col.db.all(sql, *params)  # type: ignore[assignment]
    logger.debug("_score_by_sql(%s): found %d rows", strategy, len(rows))
    return rows


# ---------------------------------------------------------------------------
# FSRS helpers
# ---------------------------------------------------------------------------

def _get_candidates_sql(
    col: Collection,
    days_back: int,
    suspended: str,
    deck_id: Union[int, None],
) -> list[int]:
    """Return DISTINCT card IDs matching period + suspended + deck filters."""
    cutoff_seconds = col.sched.day_cutoff - 86400 * (days_back + 1)
    today_start_ms = cutoff_seconds * 1000

    suspended_clause = _build_suspended_clause(suspended)
    deck_clause = ""
    params: list[int] = [today_start_ms]
    if deck_id is not None:
        deck_clause = _DECK_FILTER_CLAUSE
        params.append(deck_id)

    sql = f"""
        SELECT DISTINCT r.cid
        FROM revlog r
        JOIN cards ON cards.id = r.cid
        WHERE r.id > ?
          AND r.type != 4
          {suspended_clause}
          {deck_clause}
    """

    assert col.db is not None
    rows: list[tuple[int]] = col.db.all(sql, *params)  # type: ignore[assignment]
    cids = [row[0] for row in rows]
    logger.debug("_get_candidates_sql: found %d candidate cids", len(cids))
    return cids


def _score_hardest(card) -> Union[tuple[str, float], None]:
    """Score card by FSRS difficulty (higher = harder)."""
    if not card.memory_state:
        return None
    value = card.memory_state.difficulty
    metric = f"D: {value:.2f}"
    sort_key = -value  # higher difficulty first → most negative sort key
    return (metric, sort_key)


def _score_fragile(card) -> Union[tuple[str, float], None]:
    """Score card by FSRS stability (lower = more fragile)."""
    if not card.memory_state:
        return None
    value = card.memory_state.stability
    metric = f"S: {value:.1f}d"
    sort_key = value  # lower stability first
    return (metric, sort_key)


def _score_forgotten(col: Collection, cid: int) -> Union[tuple[str, float], None]:
    """Score card by FSRS retrievability (lower = more forgotten)."""
    try:
        stats = col.card_stats_data(cast("CardId", cid))
        value = stats.fsrs_retrievability
    except Exception as e:
        logger.debug("failed to get retrievability for card %s: %s", cid, e)
        return None
    if value < 0.001:
        return None  # no retrievability data (effectively zero)
    metric = f"R: {value:.2f}"
    sort_key = value  # lower retrievability first
    return (metric, sort_key)


def _score_by_fsrs(
    col: Collection,
    strategy: str,
    candidates: list[int],
    limit: int,
) -> list[tuple[int, str]]:
    """Score candidate cards using FSRS memory state, return top N."""
    from anki.errors import NotFoundError

    scored: list[tuple[int, str, float]] = []

    for cid in candidates:
        try:
            card = col.get_card(cast("CardId", cid))
        except NotFoundError:
            logger.debug("card %s not found (deleted?)", cid)
            continue
        except Exception as e:
            logger.warning("unexpected error fetching card %s: %s", cid, e)
            continue

        score_result = None
        if strategy == STRATEGY_HARDEST:
            score_result = _score_hardest(card)
        elif strategy == STRATEGY_FRAGILE:
            score_result = _score_fragile(card)
        elif strategy == STRATEGY_FORGOTTEN:
            score_result = _score_forgotten(col, cid)

        if score_result:
            metric, sort_key = score_result
            scored.append((cid, metric, sort_key))

    scored.sort(key=lambda x: x[2])
    result = [(cid, metric) for cid, metric, _ in scored[:limit]]
    logger.debug("_score_by_fsrs(%s): scored %d → returning %d", strategy, len(scored), len(result))
    return result


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def has_cards_by_strategy(
    col: Collection,
    days_back: int,
    suspended: str,
    deck_id: Union[int, None],
) -> bool:
    """Check whether any reviewed cards exist for the given filters.

    Lightweight check (LIMIT 1) used to distinguish "no cards at all"
    from "cards exist but note types aren't mapped" on the congrats page.
    """
    cutoff_seconds = col.sched.day_cutoff - 86400 * (days_back + 1)
    today_start_ms = cutoff_seconds * 1000

    suspended_clause = _build_suspended_clause(suspended)
    deck_clause = ""
    params: list[int] = [today_start_ms]
    if deck_id is not None:
        deck_clause = _DECK_FILTER_CLAUSE
        params.append(deck_id)

    sql = f"""
        SELECT 1
        FROM revlog r
        JOIN cards ON cards.id = r.cid
        WHERE r.id > ?
          AND r.type != 4
          {suspended_clause}
          {deck_clause}
        LIMIT 1
    """

    assert col.db is not None
    rows = col.db.all(sql, *params)
    return len(rows) > 0


def get_cards_by_strategy(
    col: Collection,
    strategy: str,
    limit: int,
    days_back: int,
    suspended: str,
    deck_id: Union[int, None],
) -> list[tuple[int, str]]:
    """Select cards using the specified strategy.

    Args:
        col: Anki collection
        strategy: One of ALL_STRATEGIES
        limit: Maximum cards to return
        days_back: How many days before today to include (0 = today only)
        suspended: One of 'exclude', 'include', 'only'
        deck_id: Filter to specific deck (None = all decks)

    Returns:
        List of (card_id, metric_display) tuples.
        metric_display is a string like "3" (fail count), "D: 0.85", "S: 2.3d", "R: 0.42".
    """
    logger.debug(
        "get_cards_by_strategy: strategy=%s limit=%d days_back=%d suspended=%s deck_id=%s",
        strategy, limit, days_back, suspended, deck_id,
    )

    if strategy in SQL_STRATEGIES:
        return _score_by_sql(col, strategy, limit, days_back, suspended, deck_id)

    if strategy in FSRS_STRATEGIES:
        candidates = _get_candidates_sql(col, days_back, suspended, deck_id)
        return _score_by_fsrs(col, strategy, candidates, limit)

    logger.debug("get_cards_by_strategy: unknown strategy %s, falling back to most_fails", strategy)
    return _score_by_sql(col, STRATEGY_MOST_FAILS, limit, days_back, suspended, deck_id)


def extract_card_data_by_strategy(
    col: Collection,
    config: Union[dict, None],
    strategy: str,
    limit: int,
    days_back: int,
    suspended: str,
    deck_id: Union[int, None],
) -> tuple[list[dict[str, Union[str, int]]], list[str]]:
    """Combine strategy-based card selection with field extraction.

    Args:
        col: Anki collection
        config: Config dict with field mappings
        strategy: One of ALL_STRATEGIES
        limit: Maximum cards to return
        days_back: How many days before today to include
        suspended: One of 'exclude', 'include', 'only'
        deck_id: Filter to specific deck

    Returns:
        Tuple of (card_data, unmapped_note_types) where:
        - card_data: List of card dicts with keys: card_id, word, definition, sentence, again_count.
          The again_count field contains the strategy-specific metric string.
        - unmapped_note_types: List of note type names that were skipped due to missing mappings.
    """
    from anki.errors import NotFoundError

    from .problematic_cards import extract_single_card

    mappings: dict[str, dict[str, str]] = (config or {}).get("mappings", {})
    results = get_cards_by_strategy(col, strategy, limit, days_back, suspended, deck_id)

    if not results:
        return [], []

    card_data: list[dict[str, Union[str, int]]] = []
    unmapped_note_types: set[str] = set()

    for cid, metric in results:
        # Try to extract the card first
        entry = extract_single_card(col, cid, metric, mappings)
        if entry is not None:
            card_data.append(entry)
        else:
            # If extraction failed, check if it's due to missing mapping
            try:
                card = col.get_card(cast("CardId", cid))
                note = card.note()
                mid_str = str(note.mid)
                note_type = col.models.get(note.mid)
                note_type_name = note_type["name"] if note_type else "Unknown"

                # Check if note type has no mapping or incomplete mapping
                mapping = mappings.get(mid_str)
                if not mapping or not all([
                    mapping.get("target_word"),
                    mapping.get("definition"),
                    mapping.get("target_sentence")
                ]):
                    unmapped_note_types.add(note_type_name)
            except NotFoundError:
                pass  # Card deleted between query and extraction
            except Exception:
                pass  # Unexpected error, ignore

    logger.debug(
        "extract_card_data_by_strategy: %d cards extracted, %d unmapped note types",
        len(card_data), len(unmapped_note_types)
    )
    return card_data, sorted(unmapped_note_types)
