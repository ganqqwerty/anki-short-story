"""Canonical annotated story fixtures for tests.

Provides well-formed and degraded AnnotatedStory dicts matching the strict
schema from STRUCTURED_OUTPUT_REQUIREMENTS.md.  Importable from both unit
tests (tests/) and e2e tests (e2e/).
"""

from __future__ import annotations

import copy
import json
from typing import Any

# Card IDs used in fixtures — keep stable so e2e tests can match them.
CARD_ID_AUFSTEHEN = 1001


def make_annotated_fixture() -> dict[str, Any]:
    """Return a valid AnnotatedStory dict with 2 paragraphs.

    Paragraph 1 (2 sentences):
      - Sentence 0: "Er steht jeden Tag auf."
        Contains a separable-verb group (aufstehen) with card_id.
      - Sentence 1: "Die Sonne scheint."
        Simple sentence, no groups.

    Paragraph 2 (1 sentence):
      - Sentence 0: "Es war ein guter Tag."
    """
    return {
        "paragraphs": [
            {
                "sentences": [
                    {
                        "original": "Er steht jeden Tag auf.",
                        "translation": "He gets up every day.",
                        "tokens": [
                            {
                                "word": "Er",
                                "translation": "he",
                                "pos": "PRON",
                                "lemma": "er",
                                "ipa": "/eːɐ̯/",
                            },
                            {
                                "word": "steht",
                                "translation": "stands",
                                "pos": "VERB",
                                "lemma": "aufstehen",
                                "ipa": "/ʃteːt/",
                                "group": 1,
                                "card_id": CARD_ID_AUFSTEHEN,
                            },
                            {
                                "word": "jeden",
                                "translation": "every",
                                "pos": "DET",
                                "lemma": "jeder",
                                "ipa": "/jeːdn̩/",
                            },
                            {
                                "word": "Tag",
                                "translation": "day",
                                "pos": "NOUN",
                                "lemma": "Tag",
                                "ipa": "/taːk/",
                            },
                            {
                                "word": "auf",
                                "translation": "up",
                                "pos": "PART",
                                "lemma": "auf",
                                "ipa": "/aʊ̯f/",
                                "group": 1,
                                "card_id": CARD_ID_AUFSTEHEN,
                                "space_after": False,
                            },
                            {"word": ".", "pos": "PUNCT"},
                        ],
                        "groups": [
                            {
                                "id": 1,
                                "phrase": "aufstehen",
                                "translation": "to get up",
                            }
                        ],
                    },
                    {
                        "original": "Die Sonne scheint.",
                        "translation": "The sun is shining.",
                        "tokens": [
                            {
                                "word": "Die",
                                "translation": "the",
                                "pos": "DET",
                                "lemma": "die",
                            },
                            {
                                "word": "Sonne",
                                "translation": "sun",
                                "pos": "NOUN",
                                "lemma": "Sonne",
                                "ipa": "/ˈzɔnə/",
                            },
                            {
                                "word": "scheint",
                                "translation": "shines",
                                "pos": "VERB",
                                "lemma": "scheinen",
                                "ipa": "/ʃaɪ̯nt/",
                                "space_after": False,
                            },
                            {"word": ".", "pos": "PUNCT"},
                        ],
                        "groups": [],
                    },
                ]
            },
            {
                "sentences": [
                    {
                        "original": "Es war ein guter Tag.",
                        "translation": "It was a good day.",
                        "tokens": [
                            {
                                "word": "Es",
                                "translation": "it",
                                "pos": "PRON",
                                "lemma": "es",
                            },
                            {
                                "word": "war",
                                "translation": "was",
                                "pos": "AUX",
                                "lemma": "sein",
                                "ipa": "/vaːɐ̯/",
                            },
                            {
                                "word": "ein",
                                "translation": "a",
                                "pos": "DET",
                                "lemma": "ein",
                            },
                            {
                                "word": "guter",
                                "translation": "good",
                                "pos": "ADJ",
                                "lemma": "gut",
                                "ipa": "/ˈɡuːtɐ/",
                            },
                            {
                                "word": "Tag",
                                "translation": "day",
                                "pos": "NOUN",
                                "lemma": "Tag",
                                "ipa": "/taːk/",
                                "space_after": False,
                            },
                            {"word": ".", "pos": "PUNCT"},
                        ],
                        "groups": [],
                    }
                ]
            },
        ]
    }


def make_degraded_fixture() -> dict[str, Any]:
    """Return a fixture where sentence 1 has a reconstruction mismatch.

    Sentence 1 (paragraph 0, sentence index 1) has ``original`` =
    "Die Sonne scheint." but the tokens spell "Die Sone scheint."
    (typo in ``word``).  This triggers per-sentence fallback (FB-S1).
    """
    data = make_annotated_fixture()
    bad_sentence = data["paragraphs"][0]["sentences"][1]
    # Introduce typo: "Sonne" → "Sone"
    bad_sentence["tokens"][1] = {
        "word": "Sone",
        "translation": "sun",
        "pos": "NOUN",
        "lemma": "Sonne",
        "ipa": "/ˈzɔnə/",
    }
    return data


def make_annotated_fixture_json() -> str:
    """Return the canonical fixture as a JSON string (for LLM mock responses)."""
    return json.dumps(make_annotated_fixture())


def make_degraded_fixture_json() -> str:
    """Return the degraded fixture as a JSON string."""
    return json.dumps(make_degraded_fixture())


def make_minimal_valid_fixture() -> dict[str, Any]:
    """Return a minimal fixture with only required fields on tokens."""
    return {
        "paragraphs": [
            {
                "sentences": [
                    {
                        "original": "Hallo.",
                        "translation": "Hello.",
                        "tokens": [
                            {"word": "Hallo", "pos": "INTJ", "space_after": False},
                            {"word": ".", "pos": "PUNCT"},
                        ],
                        "groups": [],
                    }
                ]
            }
        ]
    }


# Card IDs for card-linking test fixtures
CARD_ID_GEHEN = 2001
CARD_ID_BANK_FINANCIAL = 3001
CARD_ID_BANK_BENCH = 3002


def make_fixture_with_card_recovery() -> dict[str, Any]:
    """Fixture where a token's lemma matches a card word but model omitted card_id.

    Token "geht" (lemma="gehen") should be recovered to card CARD_ID_GEHEN
    by backend lemma matching.
    """
    return {
        "paragraphs": [
            {
                "sentences": [
                    {
                        "original": "Er geht zur Schule.",
                        "translation": "He goes to school.",
                        "tokens": [
                            {"word": "Er", "translation": "he", "pos": "PRON", "lemma": "er"},
                            {
                                "word": "geht",
                                "translation": "goes",
                                "pos": "VERB",
                                "lemma": "gehen",
                                "ipa": "/ɡeːt/",
                                # No card_id — backend should recover it
                            },
                            {"word": "zur", "translation": "to the", "pos": "ADP", "lemma": "zu"},
                            {"word": "Schule", "translation": "school", "pos": "NOUN", "lemma": "Schule", "space_after": False},
                            {"word": ".", "pos": "PUNCT"},
                        ],
                        "groups": [],
                    }
                ]
            }
        ]
    }


def make_fixture_with_ambiguous_cards() -> dict[str, Any]:
    """Fixture where a token lemma matches two different cards (tie-breaking test).

    Token "Bank" (lemma="Bank") matches both CARD_ID_BANK_FINANCIAL and
    CARD_ID_BANK_BENCH. Visible-order tie-breaking should pick the first.
    """
    return {
        "paragraphs": [
            {
                "sentences": [
                    {
                        "original": "Die Bank ist alt.",
                        "translation": "The bank is old.",
                        "tokens": [
                            {"word": "Die", "translation": "the", "pos": "DET", "lemma": "die"},
                            {
                                "word": "Bank",
                                "translation": "bank",
                                "pos": "NOUN",
                                "lemma": "Bank",
                                "ipa": "/baŋk/",
                                # No card_id — two cards match, visible order decides
                            },
                            {"word": "ist", "translation": "is", "pos": "AUX", "lemma": "sein"},
                            {"word": "alt", "translation": "old", "pos": "ADJ", "lemma": "alt", "space_after": False},
                            {"word": ".", "pos": "PUNCT"},
                        ],
                        "groups": [],
                    }
                ]
            }
        ]
    }


def make_fixture_with_missing_fields() -> dict[str, Any]:
    """Fixture with tokens missing optional fields (ipa, lemma, translation).

    Tests E2E-9: missing fields should be hidden in tooltip, not show placeholders.
    """
    return {
        "paragraphs": [
            {
                "sentences": [
                    {
                        "original": "Ja, gut.",
                        "translation": "Yes, good.",
                        "tokens": [
                            {
                                "word": "Ja",
                                "pos": "INTJ",
                                # No translation, no lemma, no ipa
                                "space_after": False,
                            },
                            {"word": ",", "pos": "PUNCT"},
                            {
                                "word": "gut",
                                "translation": "good",
                                "pos": "ADJ",
                                # Has translation but no lemma, no ipa
                                "space_after": False,
                            },
                            {"word": ".", "pos": "PUNCT"},
                        ],
                        "groups": [],
                    }
                ]
            }
        ]
    }


def make_fixture_with_card_recovery_json() -> str:
    return json.dumps(make_fixture_with_card_recovery())


def make_fixture_with_ambiguous_cards_json() -> str:
    return json.dumps(make_fixture_with_ambiguous_cards())


def make_fixture_with_missing_fields_json() -> str:
    return json.dumps(make_fixture_with_missing_fields())
