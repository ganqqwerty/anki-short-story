"""Stage 3 unit tests — backend card-link resolution.

Tests for the card_linker module (to be created: anki_short_story.card_linker).
Tests validate card_id preservation, lemma-based recovery, visible-order
tie-breaking, and full story resolution.

All tests are expected to FAIL until Stage 3 implementation lands.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from e2e.fixtures.annotated_story import (
    CARD_ID_AUFSTEHEN,
    CARD_ID_BANK_BENCH,
    CARD_ID_BANK_FINANCIAL,
    CARD_ID_GEHEN,
    make_annotated_fixture,
    make_fixture_with_ambiguous_cards,
    make_fixture_with_card_recovery,
)

card_linker = pytest.importorskip(
    "anki_short_story.card_linker",
    reason="Stage 3 implementation not yet available",
)

resolve_card_links = card_linker.resolve_card_links


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _card(card_id: int, word: str) -> dict:
    """Build a minimal visible-card dict."""
    return {"card_id": card_id, "word": word, "definition": f"def-{word}", "sentence": f"sent-{word}"}


def _get_all_tokens(story_data: dict) -> list[dict]:
    """Flatten all tokens from a story_data dict."""
    tokens = []
    for para in story_data["paragraphs"]:
        for sent in para["sentences"]:
            tokens.extend(sent["tokens"])
    return tokens


# ===========================================================================
# 1a. Preserved card_id validation
# ===========================================================================


class TestCardIdPreservation:

    def test_valid_card_id_preserved(self) -> None:
        """Token with card_id matching a visible card keeps it."""
        fixture = make_annotated_fixture()
        visible_cards = [_card(CARD_ID_AUFSTEHEN, "aufstehen")]
        resolved = resolve_card_links(fixture, visible_cards)
        tokens = _get_all_tokens(resolved)
        card_tokens = [t for t in tokens if t.get("card_id") == CARD_ID_AUFSTEHEN]
        assert len(card_tokens) >= 1

    def test_invalid_card_id_cleared(self) -> None:
        """Token with card_id NOT in visible cards gets cleared."""
        fixture = make_annotated_fixture()
        # Pass empty visible cards — no card 1001 available
        resolved = resolve_card_links(fixture, [])
        tokens = _get_all_tokens(resolved)
        for t in tokens:
            assert t.get("card_id") is None, f"Token {t['word']} should have no card_id"

    def test_card_id_zero_or_negative_cleared(self) -> None:
        """Token with card_id 0 or negative gets cleared."""
        fixture = make_fixture_with_card_recovery()
        # Inject a bad card_id
        fixture["paragraphs"][0]["sentences"][0]["tokens"][1]["card_id"] = 0
        visible_cards = [_card(CARD_ID_GEHEN, "gehen")]
        resolved = resolve_card_links(fixture, visible_cards)
        token = resolved["paragraphs"][0]["sentences"][0]["tokens"][1]
        # Should recover via lemma, not keep card_id=0
        assert token.get("card_id") != 0


# ===========================================================================
# 1b. Lemma-based recovery
# ===========================================================================


class TestLemmaRecovery:

    def test_lemma_matches_card_word_exact(self) -> None:
        """Token lemma exactly matches card word → card_id recovered."""
        fixture = make_fixture_with_card_recovery()
        visible_cards = [_card(CARD_ID_GEHEN, "gehen")]
        resolved = resolve_card_links(fixture, visible_cards)
        # "geht" token (lemma="gehen") should get CARD_ID_GEHEN
        token = resolved["paragraphs"][0]["sentences"][0]["tokens"][1]
        assert token.get("card_id") == CARD_ID_GEHEN

    def test_lemma_matches_card_word_case_insensitive(self) -> None:
        """Token lemma="Gehen" matches card word="gehen" (case insensitive)."""
        fixture = make_fixture_with_card_recovery()
        fixture["paragraphs"][0]["sentences"][0]["tokens"][1]["lemma"] = "Gehen"
        visible_cards = [_card(CARD_ID_GEHEN, "gehen")]
        resolved = resolve_card_links(fixture, visible_cards)
        token = resolved["paragraphs"][0]["sentences"][0]["tokens"][1]
        assert token.get("card_id") == CARD_ID_GEHEN

    def test_lemma_does_not_match_unrelated_card(self) -> None:
        """Token lemma doesn't match any card → no card_id."""
        fixture = make_fixture_with_card_recovery()
        # Only card is "laufen" — doesn't match lemma "gehen"
        visible_cards = [_card(9999, "laufen")]
        resolved = resolve_card_links(fixture, visible_cards)
        token = resolved["paragraphs"][0]["sentences"][0]["tokens"][1]
        assert token.get("card_id") is None

    def test_inflected_token_recovery(self) -> None:
        """Token word="geht" with lemma="gehen" recovered to card "gehen"."""
        fixture = make_fixture_with_card_recovery()
        visible_cards = [_card(CARD_ID_GEHEN, "gehen")]
        resolved = resolve_card_links(fixture, visible_cards)
        token = resolved["paragraphs"][0]["sentences"][0]["tokens"][1]
        assert token["word"] == "geht"
        assert token.get("card_id") == CARD_ID_GEHEN

    def test_recovery_only_uses_visible_cards(self) -> None:
        """Recovery matches only against the provided visible cards list."""
        fixture = make_fixture_with_card_recovery()
        # Card "gehen" exists but is NOT in visible cards
        visible_cards = [_card(9999, "laufen")]
        resolved = resolve_card_links(fixture, visible_cards)
        token = resolved["paragraphs"][0]["sentences"][0]["tokens"][1]
        assert token.get("card_id") is None


# ===========================================================================
# 1c. Visible-order tie-breaking
# ===========================================================================


class TestVisibleOrderTieBreaking:

    def test_multiple_cards_same_lemma_first_visible_wins(self) -> None:
        """Two cards match "Bank" → first in visible order wins."""
        fixture = make_fixture_with_ambiguous_cards()
        visible_cards = [
            _card(CARD_ID_BANK_FINANCIAL, "Bank"),
            _card(CARD_ID_BANK_BENCH, "Bank"),
        ]
        resolved = resolve_card_links(fixture, visible_cards)
        token = resolved["paragraphs"][0]["sentences"][0]["tokens"][1]
        assert token.get("card_id") == CARD_ID_BANK_FINANCIAL

    def test_tie_breaking_is_deterministic(self) -> None:
        """Same input twice → same result."""
        fixture = make_fixture_with_ambiguous_cards()
        visible_cards = [
            _card(CARD_ID_BANK_FINANCIAL, "Bank"),
            _card(CARD_ID_BANK_BENCH, "Bank"),
        ]
        r1 = resolve_card_links(fixture, visible_cards)
        r2 = resolve_card_links(fixture, visible_cards)
        t1 = r1["paragraphs"][0]["sentences"][0]["tokens"][1]
        t2 = r2["paragraphs"][0]["sentences"][0]["tokens"][1]
        assert t1.get("card_id") == t2.get("card_id")

    def test_visible_order_uses_card_list_index(self) -> None:
        """Reversed card order → second card (now first in list) wins."""
        fixture = make_fixture_with_ambiguous_cards()
        visible_cards = [
            _card(CARD_ID_BANK_BENCH, "Bank"),      # Now first
            _card(CARD_ID_BANK_FINANCIAL, "Bank"),   # Now second
        ]
        resolved = resolve_card_links(fixture, visible_cards)
        token = resolved["paragraphs"][0]["sentences"][0]["tokens"][1]
        assert token.get("card_id") == CARD_ID_BANK_BENCH


# ===========================================================================
# 1d. Unresolved tokens
# ===========================================================================


class TestUnresolvedTokens:

    def test_unresolved_token_has_no_card_id(self) -> None:
        """Token without card_id and non-matching lemma stays regular."""
        fixture = make_fixture_with_card_recovery()
        visible_cards = [_card(CARD_ID_GEHEN, "gehen")]
        resolved = resolve_card_links(fixture, visible_cards)
        # "Er" token — lemma "er" doesn't match "gehen"
        token = resolved["paragraphs"][0]["sentences"][0]["tokens"][0]
        assert token.get("card_id") is None

    def test_punct_tokens_never_get_card_id(self) -> None:
        """PUNCT tokens are never matched even if word matches."""
        fixture = make_fixture_with_card_recovery()
        # Contrived: add a card with word "." — should still not match
        visible_cards = [_card(9999, ".")]
        resolved = resolve_card_links(fixture, visible_cards)
        punct_tokens = [t for t in _get_all_tokens(resolved) if t["pos"] == "PUNCT"]
        for t in punct_tokens:
            assert t.get("card_id") is None


# ===========================================================================
# 1e. Full story resolution
# ===========================================================================


class TestFullStoryResolution:

    def test_resolve_story_cards_modifies_story_data(self) -> None:
        """resolve_card_links processes all tokens and returns enriched data."""
        fixture = make_annotated_fixture()
        visible_cards = [_card(CARD_ID_AUFSTEHEN, "aufstehen")]
        resolved = resolve_card_links(fixture, visible_cards)
        assert "paragraphs" in resolved
        tokens = _get_all_tokens(resolved)
        assert len(tokens) > 0

    def test_resolve_preserves_non_card_fields(self) -> None:
        """All non-card_id fields are untouched."""
        fixture = make_annotated_fixture()
        original_tokens = _get_all_tokens(fixture)
        visible_cards = [_card(CARD_ID_AUFSTEHEN, "aufstehen")]
        resolved = resolve_card_links(fixture, visible_cards)
        resolved_tokens = _get_all_tokens(resolved)

        for orig, res in zip(original_tokens, resolved_tokens, strict=True):
            assert orig["word"] == res["word"]
            assert orig["pos"] == res["pos"]
            if "translation" in orig:
                assert orig["translation"] == res["translation"]
            if "lemma" in orig:
                assert orig["lemma"] == res["lemma"]
