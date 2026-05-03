"""Tests for card_strategies.py — card selection strategies.

Tests run outside Anki via mocks in conftest.py.
"""

import json
import sqlite3
from types import SimpleNamespace
from typing import Union
from unittest.mock import MagicMock

import pytest

from anki_short_story.card_strategies import (
    ALL_STRATEGIES,
    FSRS_STRATEGIES,
    SQL_STRATEGIES,
    STRATEGY_FORGOTTEN,
    STRATEGY_FRAGILE,
    STRATEGY_HARDEST,
    STRATEGY_MOST_FAILS,
    STRATEGY_MOST_FAILS_HARDS,
    SUSPENDED_EXCLUDE,
    SUSPENDED_INCLUDE,
    SUSPENDED_ONLY,
    _build_suspended_clause,
    _get_candidates_sql,
    _score_by_fsrs,
    _score_by_sql,
    extract_card_data_by_strategy,
    get_cards_by_strategy,
    is_fsrs_enabled,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_MODEL_ID = 100
_MODEL_FIELDS = ["Front", "Def", "Sent"]
_FULL_MAPPING = {"target_word": "Front", "definition": "Def", "target_sentence": "Sent"}
_FULL_CONFIG = {"mappings": {str(_MODEL_ID): _FULL_MAPPING}}


def _col(
    *,
    day_cutoff: int = 1_000_000,
    db_rows: Union[list, None] = None,
    cards: Union[dict[int, tuple[int, list[str]]], None] = None,
    models: Union[dict[int, list[str]], None] = None,
    fsrs_enabled: bool = False,
):
    """Build a mock collection with optional FSRS support."""
    if cards is None:
        cards = {}
    if models is None:
        models = {}
    if db_rows is None:
        db_rows = [(cid, "1") for cid in cards]

    col = MagicMock()
    col.sched.day_cutoff = day_cutoff
    col.db.all.return_value = db_rows

    # FSRS config
    configs_for_update = MagicMock()
    configs_for_update.fsrs = fsrs_enabled
    col.decks.get_deck_configs_for_update.return_value = configs_for_update

    def _get_card(cid):
        if cid not in cards:
            raise Exception(f"card {cid} not found")
        mid, fields = cards[cid]
        card = MagicMock()
        card.note.return_value.mid = mid
        card.note.return_value.fields = fields
        return card

    def _get_model(mid):
        if mid not in models:
            return None
        return {
            "name": f"Model{mid}",  # Add name field for note type
            "flds": [{"name": name, "ord": i} for i, name in enumerate(models[mid])]
        }

    col.get_card = _get_card
    col.models.get = _get_model
    return col


class _SqliteDb:
    def __init__(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("CREATE TABLE cards (id INTEGER PRIMARY KEY, did INTEGER, queue INTEGER)")
        self.conn.execute(
            "CREATE TABLE revlog (id INTEGER PRIMARY KEY, cid INTEGER, ease INTEGER, type INTEGER)"
        )

    def add_card(self, cid: int, deck_id: int, queue: int = 0) -> None:
        self.conn.execute(
            "INSERT INTO cards (id, did, queue) VALUES (?, ?, ?)",
            (cid, deck_id, queue),
        )

    def add_revlog(self, rid: int, cid: int, ease: int, review_type: int = 0) -> None:
        self.conn.execute(
            "INSERT INTO revlog (id, cid, ease, type) VALUES (?, ?, ?, ?)",
            (rid, cid, ease, review_type),
        )
        self.conn.commit()

    def all(self, sql: str, *params):
        cur = self.conn.execute(sql, params)
        return cur.fetchall()

    def close(self) -> None:
        if self.conn is None:
            return
        self.conn.close()
        self.conn = None


_OPEN_SQLITE_DBS: list["_SqliteDb"] = []


@pytest.fixture(autouse=True)
def _cleanup_sqlite_dbs():
    yield
    while _OPEN_SQLITE_DBS:
        _OPEN_SQLITE_DBS.pop().close()


def _sqlite_col(*, day_cutoff: int = 1_000_000):
    db = _SqliteDb()
    _OPEN_SQLITE_DBS.append(db)
    col = SimpleNamespace()
    col.sched = SimpleNamespace(day_cutoff=day_cutoff)
    col.db = db
    return col


def _today_start_ms(day_cutoff: int, days_back: int = 0) -> int:
    return (day_cutoff - 86400 * (days_back + 1)) * 1000


def _seed_sql_strategy_data(col, day_cutoff: int = 1_000_000) -> None:
    recent = _today_start_ms(day_cutoff) + 100
    within_week = _today_start_ms(day_cutoff, 6) + 100

    col.db.add_card(1, deck_id=10, queue=0)
    col.db.add_card(2, deck_id=10, queue=0)
    col.db.add_card(3, deck_id=10, queue=-1)
    col.db.add_card(4, deck_id=99, queue=0)

    col.db.add_revlog(recent + 1, 1, ease=1)
    col.db.add_revlog(recent + 2, 1, ease=1)
    col.db.add_revlog(recent + 3, 1, ease=2)
    col.db.add_revlog(within_week + 4, 2, ease=1)
    col.db.add_revlog(recent + 5, 2, ease=2)
    col.db.add_revlog(recent + 6, 3, ease=1)
    col.db.add_revlog(recent + 7, 4, ease=1)
    col.db.add_revlog(recent + 8, 1, ease=1, review_type=4)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------


class TestConstants:
    def test_strategy_sets_disjoint(self):
        assert SQL_STRATEGIES & FSRS_STRATEGIES == set()

    def test_all_strategies_is_union(self):
        assert ALL_STRATEGIES == SQL_STRATEGIES | FSRS_STRATEGIES


# ---------------------------------------------------------------------------
# _build_suspended_clause
# ---------------------------------------------------------------------------


class TestBuildSuspendedClause:
    def test_exclude(self):
        clause = _build_suspended_clause(SUSPENDED_EXCLUDE)
        assert "queue != -1" in clause

    def test_only(self):
        clause = _build_suspended_clause(SUSPENDED_ONLY)
        assert "queue = -1" in clause

    def test_include(self):
        clause = _build_suspended_clause(SUSPENDED_INCLUDE)
        assert clause == ""


# ---------------------------------------------------------------------------
# is_fsrs_enabled
# ---------------------------------------------------------------------------


class TestIsFsrsEnabled:
    def test_fsrs_enabled(self):
        col = _col(fsrs_enabled=True)
        assert is_fsrs_enabled(col, 1) is True

    def test_fsrs_disabled(self):
        col = _col(fsrs_enabled=False)
        assert is_fsrs_enabled(col, 1) is False

    def test_no_deck_id(self):
        col = _col()
        assert is_fsrs_enabled(col, None) is False

    def test_exception_returns_false(self):
        col = MagicMock()
        col.decks.get_deck_configs_for_update.side_effect = Exception("fail")
        assert is_fsrs_enabled(col, 1) is False


# ---------------------------------------------------------------------------
# _score_by_sql
# ---------------------------------------------------------------------------


class TestScoreBySql:
    def test_most_fails_counts_only_again_reviews(self):
        col = _sqlite_col()
        _seed_sql_strategy_data(col)

        result = _score_by_sql(col, STRATEGY_MOST_FAILS, 10, 0, SUSPENDED_EXCLUDE, None)

        assert result == [(1, "2"), (4, "1")]

    def test_most_fails_hards_counts_again_and_hard_reviews(self):
        col = _sqlite_col()
        _seed_sql_strategy_data(col)

        result = _score_by_sql(col, STRATEGY_MOST_FAILS_HARDS, 10, 0, SUSPENDED_EXCLUDE, None)

        assert result == [(1, "3"), (2, "1"), (4, "1")]

    def test_suspended_exclude_omits_suspended_cards(self):
        col = _sqlite_col()
        _seed_sql_strategy_data(col)

        result = _score_by_sql(col, STRATEGY_MOST_FAILS, 10, 0, SUSPENDED_EXCLUDE, None)

        assert (3, "1") not in result

    def test_suspended_only_returns_only_suspended_cards(self):
        col = _sqlite_col()
        _seed_sql_strategy_data(col)

        result = _score_by_sql(col, STRATEGY_MOST_FAILS, 10, 0, SUSPENDED_ONLY, None)

        assert result == [(3, "1")]

    def test_suspended_include_returns_both_active_and_suspended_cards(self):
        col = _sqlite_col()
        _seed_sql_strategy_data(col)

        result = _score_by_sql(col, STRATEGY_MOST_FAILS, 10, 0, SUSPENDED_INCLUDE, None)

        assert result == [(1, "2"), (3, "1"), (4, "1")]

    def test_deck_filter_limits_results_to_requested_deck(self):
        col = _sqlite_col()
        _seed_sql_strategy_data(col)

        result = _score_by_sql(col, STRATEGY_MOST_FAILS, 10, 0, SUSPENDED_INCLUDE, 10)

        assert result == [(1, "2"), (3, "1")]

    def test_days_back_expands_review_window(self):
        col = _sqlite_col()
        _seed_sql_strategy_data(col)

        today_only = _score_by_sql(col, STRATEGY_MOST_FAILS, 10, 0, SUSPENDED_INCLUDE, 10)
        last_week = _score_by_sql(col, STRATEGY_MOST_FAILS, 10, 6, SUSPENDED_INCLUDE, 10)

        assert today_only == [(1, "2"), (3, "1")]
        assert last_week == [(1, "2"), (2, "1"), (3, "1")]


# ---------------------------------------------------------------------------
# _get_candidates_sql
# ---------------------------------------------------------------------------


class TestGetCandidatesSql:
    def test_returns_distinct_cids(self):
        col = _sqlite_col()
        _seed_sql_strategy_data(col)

        result = _get_candidates_sql(col, 0, SUSPENDED_EXCLUDE, None)

        assert result == [1, 2, 4]

    def test_suspended_only_returns_only_suspended_candidate_ids(self):
        col = _sqlite_col()
        _seed_sql_strategy_data(col)

        result = _get_candidates_sql(col, 0, SUSPENDED_ONLY, None)

        assert result == [3]

    def test_deck_filter_limits_candidate_ids(self):
        col = _sqlite_col()
        _seed_sql_strategy_data(col)

        result = _get_candidates_sql(col, 0, SUSPENDED_INCLUDE, 99)

        assert result == [4]


# ---------------------------------------------------------------------------
# _score_by_fsrs
# ---------------------------------------------------------------------------


class TestScoreByFsrs:
    def _col_with_fsrs_cards(self, card_data):
        """Build a mock col where cards have FSRS memory_state.

        card_data: dict mapping cid → (difficulty, stability)
        """
        col = MagicMock()

        def _get_card(cid):
            if cid not in card_data:
                raise Exception(f"card {cid} not found")
            diff, stab = card_data[cid]
            card = MagicMock()
            card.memory_state.difficulty = diff
            card.memory_state.stability = stab
            return card

        col.get_card = _get_card
        return col

    def test_hardest_sorts_by_difficulty_desc(self):
        col = self._col_with_fsrs_cards({
            1: (0.5, 10.0),
            2: (0.9, 10.0),
            3: (0.3, 10.0),
        })
        result = _score_by_fsrs(col, STRATEGY_HARDEST, [1, 2, 3], 10)
        # Highest difficulty first
        assert result[0][0] == 2  # D=0.9
        assert result[1][0] == 1  # D=0.5
        assert result[2][0] == 3  # D=0.3

    def test_hardest_metric_format(self):
        col = self._col_with_fsrs_cards({1: (0.85, 10.0)})
        result = _score_by_fsrs(col, STRATEGY_HARDEST, [1], 10)
        assert result[0][1] == "D: 0.85"

    def test_fragile_sorts_by_stability_asc(self):
        col = self._col_with_fsrs_cards({
            1: (0.5, 30.0),
            2: (0.5, 2.0),
            3: (0.5, 15.0),
        })
        result = _score_by_fsrs(col, STRATEGY_FRAGILE, [1, 2, 3], 10)
        # Lowest stability first
        assert result[0][0] == 2  # S=2.0
        assert result[1][0] == 3  # S=15.0
        assert result[2][0] == 1  # S=30.0

    def test_fragile_metric_format(self):
        col = self._col_with_fsrs_cards({1: (0.5, 2.3)})
        result = _score_by_fsrs(col, STRATEGY_FRAGILE, [1], 10)
        assert result[0][1] == "S: 2.3d"

    def test_forgotten_sorts_by_retrievability_asc(self):
        col = MagicMock()
        # cards with different retrievability
        stats_map = {
            1: MagicMock(fsrs_retrievability=0.9),
            2: MagicMock(fsrs_retrievability=0.3),
            3: MagicMock(fsrs_retrievability=0.6),
        }
        col.card_stats_data = lambda cid: stats_map[cid]
        col.get_card = MagicMock()

        result = _score_by_fsrs(col, STRATEGY_FORGOTTEN, [1, 2, 3], 10)
        assert result[0][0] == 2  # R=0.3
        assert result[1][0] == 3  # R=0.6
        assert result[2][0] == 1  # R=0.9

    def test_forgotten_metric_format(self):
        col = MagicMock()
        col.card_stats_data.return_value = MagicMock(fsrs_retrievability=0.42)
        result = _score_by_fsrs(col, STRATEGY_FORGOTTEN, [1], 10)
        assert result[0][1] == "R: 0.42"

    def test_limit_applied(self):
        col = self._col_with_fsrs_cards({
            1: (0.9, 10.0),
            2: (0.8, 10.0),
            3: (0.7, 10.0),
        })
        result = _score_by_fsrs(col, STRATEGY_HARDEST, [1, 2, 3], 2)
        assert len(result) == 2

    def test_skips_cards_without_memory_state(self):
        col = MagicMock()
        card_with = MagicMock()
        card_with.memory_state.difficulty = 0.5
        card_without = MagicMock()
        card_without.memory_state = None

        def _get_card(cid):
            return card_with if cid == 1 else card_without

        col.get_card = _get_card
        result = _score_by_fsrs(col, STRATEGY_HARDEST, [1, 2], 10)
        assert len(result) == 1
        assert result[0][0] == 1

    def test_forgotten_skips_zero_retrievability(self):
        col = MagicMock()
        col.card_stats_data.return_value = MagicMock(fsrs_retrievability=0.0)
        result = _score_by_fsrs(col, STRATEGY_FORGOTTEN, [1], 10)
        assert len(result) == 0


# ---------------------------------------------------------------------------
# get_cards_by_strategy — dispatcher
# ---------------------------------------------------------------------------


class TestGetCardsByStrategy:
    def test_sql_strategy_uses_sql(self):
        col = _col(db_rows=[(1, "3")])
        result = get_cards_by_strategy(col, STRATEGY_MOST_FAILS, 10, 0, SUSPENDED_EXCLUDE, None)
        assert result == [(1, "3")]

    def test_unknown_strategy_falls_back(self):
        col = _col(db_rows=[(1, "1")])
        result = get_cards_by_strategy(col, "nonexistent", 10, 0, SUSPENDED_EXCLUDE, None)
        # Should fall back to most_fails and still return results
        assert result == [(1, "1")]


# ---------------------------------------------------------------------------
# extract_card_data_by_strategy
# ---------------------------------------------------------------------------


class TestExtractCardDataByStrategy:
    def test_basic_extraction(self):
        col = _col(
            cards={1: (_MODEL_ID, ["word1", "def1", "sent1"])},
            models={_MODEL_ID: _MODEL_FIELDS},
            db_rows=[(1, "3")],
        )
        data, unmapped = extract_card_data_by_strategy(
            col, _FULL_CONFIG, STRATEGY_MOST_FAILS, 10, 0, SUSPENDED_EXCLUDE, None
        )
        assert len(data) == 1
        assert data[0]["word"] == "word1"
        assert data[0]["again_count"] == "3"
        assert unmapped == []

    def test_empty_results(self):
        col = _col(db_rows=[])
        data, unmapped = extract_card_data_by_strategy(
            col, _FULL_CONFIG, STRATEGY_MOST_FAILS, 10, 0, SUSPENDED_EXCLUDE, None
        )
        assert data == []
        assert unmapped == []

    def test_skips_unconfigured_cards(self):
        col = _col(
            cards={1: (_MODEL_ID, ["word", "def", "sent"])},
            models={_MODEL_ID: _MODEL_FIELDS},
            db_rows=[(1, "1")],
        )
        data, unmapped = extract_card_data_by_strategy(
            col, {"mappings": {}}, STRATEGY_MOST_FAILS, 10, 0, SUSPENDED_EXCLUDE, None
        )
        assert data == []
        assert len(unmapped) == 1  # The unmapped note type should be tracked


# ---------------------------------------------------------------------------
# Bridge command parsing — refresh_cards
# ---------------------------------------------------------------------------


class TestRefreshCardsBridgeCommand:
    def test_parse_refresh_cards_command(self):
        payload = {"strategy": "most_fails", "days_back": 6, "suspended": "exclude"}
        url = "refresh_cards:" + json.dumps(payload)
        prefix = "refresh_cards:"
        assert url.startswith(prefix)
        parsed = json.loads(url[len(prefix):])
        assert parsed["strategy"] == "most_fails"
        assert parsed["days_back"] == 6
        assert parsed["suspended"] == "exclude"

    def test_command_prefix_detection(self):
        url = 'refresh_cards:{"strategy":"most_fails"}'
        assert url.startswith("refresh_cards:")
        assert not url.startswith("generate_story:")


# ---------------------------------------------------------------------------
# has_cards_by_strategy
# ---------------------------------------------------------------------------


class TestHasCardsByStrategy:
    """Test the has_cards_by_strategy helper function."""

    def test_returns_true_when_cards_exist(self):
        from anki_short_story.card_strategies import has_cards_by_strategy

        col = MagicMock()
        col.sched.day_cutoff = 1000000000
        col.db.all.return_value = [(1,)]  # Non-empty result

        result = has_cards_by_strategy(col, days_back=0, suspended="exclude", deck_id=None)

        assert result is True
        col.db.all.assert_called_once()

    def test_returns_false_when_no_cards(self):
        from anki_short_story.card_strategies import has_cards_by_strategy

        col = MagicMock()
        col.sched.day_cutoff = 1000000000
        col.db.all.return_value = []  # Empty result

        result = has_cards_by_strategy(col, days_back=0, suspended="exclude", deck_id=None)

        assert result is False

    def test_with_deck_filter(self):
        from anki_short_story.card_strategies import has_cards_by_strategy

        col = MagicMock()
        col.sched.day_cutoff = 1000000000
        col.db.all.return_value = [(1,)]

        result = has_cards_by_strategy(col, days_back=1, suspended="include", deck_id=123)

        assert result is True
        # Verify deck_id was passed to query
        call_args = col.db.all.call_args
        assert 123 in call_args[0]  # deck_id in params

    def test_with_suspended_only(self):
        from anki_short_story.card_strategies import has_cards_by_strategy

        col = MagicMock()
        col.sched.day_cutoff = 1000000000
        col.db.all.return_value = []

        result = has_cards_by_strategy(col, days_back=7, suspended="only", deck_id=None)

        assert result is False


# ---------------------------------------------------------------------------
# FSRS scoring error paths
# ---------------------------------------------------------------------------


class TestFSRSScoringErrorPaths:
    """Test error handling in FSRS scoring helpers."""

    def test_score_hardest_returns_none_when_no_memory_state(self):
        from anki_short_story.card_strategies import _score_hardest

        card = MagicMock()
        card.memory_state = None

        result = _score_hardest(card)

        assert result is None

    def test_score_fragile_returns_none_when_no_memory_state(self):
        from anki_short_story.card_strategies import _score_fragile

        card = MagicMock()
        card.memory_state = None

        result = _score_fragile(card)

        assert result is None

    def test_score_forgotten_handles_retrievability_error(self):
        from anki_short_story.card_strategies import _score_forgotten

        col = MagicMock()
        col.card_stats_data.side_effect = Exception("Database error")

        result = _score_forgotten(col, cid=123)

        assert result is None

    def test_score_forgotten_returns_none_for_zero_retrievability(self):
        from anki_short_story.card_strategies import _score_forgotten

        col = MagicMock()
        stats = MagicMock()
        stats.fsrs_retrievability = 0.0001  # Below threshold
        col.card_stats_data.return_value = stats

        result = _score_forgotten(col, cid=123)

        assert result is None
