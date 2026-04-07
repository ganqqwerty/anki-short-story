"""Tests for story_service.py — pure story generation logic.

These tests run outside Anki via mocks in conftest.py.
"""

import json
from unittest.mock import MagicMock, patch

from anki_short_story.errors import LLMResult, auth_error
from anki_short_story.story_service import (
    _ANNOTATED_MIN_MAX_TOKENS,
    _ANNOTATED_RETRY_MIN_MAX_TOKENS,
    build_variable_context,
    generate_story,
    get_card_data_by_ids,
    get_last_raw_llm_answer,
    get_last_visible_cards,
    refine_story,
    render_prompt_preview,
)

# ---------------------------------------------------------------------------
# get_card_data_by_ids
# ---------------------------------------------------------------------------

_MODEL_ID = 100
_MODEL_FIELDS = ["Front", "Def", "Sent"]
_FULL_MAPPING = {"target_word": "Front", "definition": "Def", "target_sentence": "Sent"}
_FULL_CONFIG = {"mappings": {str(_MODEL_ID): _FULL_MAPPING}}


def _with_languages(config: dict) -> dict:
    config = json.loads(json.dumps(config))
    config.setdefault("target_language", "German")
    config.setdefault("translation_language", "English")
    return config


def _col_for_ids(cards: dict[int, tuple[int, list[str]]], models: dict[int, list[str]]):
    """Build a mock collection for get_card_data_by_ids tests."""
    col = MagicMock()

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
        return {"flds": [{"name": name, "ord": i} for i, name in enumerate(models[mid])]}

    col.get_card = _get_card
    col.models.get = _get_model
    return col


class TestGetCardDataByIds:
    def test_extracts_mapped_cards(self):
        col = _col_for_ids(
            cards={1: (_MODEL_ID, ["w1", "d1", "s1"]), 2: (_MODEL_ID, ["w2", "d2", "s2"])},
            models={_MODEL_ID: _MODEL_FIELDS},
        )
        data = get_card_data_by_ids(col, _FULL_CONFIG, [1, 2])
        assert len(data) == 2
        assert data[0]["word"] == "w1"
        assert data[1]["word"] == "w2"

    def test_skips_unmapped_cards(self):
        col = _col_for_ids(
            cards={1: (_MODEL_ID, ["w1", "d1", "s1"]), 2: (999, ["w2", "d2", "s2"])},
            models={_MODEL_ID: _MODEL_FIELDS, 999: ["A", "B", "C"]},
        )
        data = get_card_data_by_ids(col, _FULL_CONFIG, [1, 2])
        assert len(data) == 1
        assert data[0]["card_id"] == 1

    def test_skips_deleted_cards(self):
        col = _col_for_ids(
            cards={1: (_MODEL_ID, ["w1", "d1", "s1"])},
            models={_MODEL_ID: _MODEL_FIELDS},
        )
        data = get_card_data_by_ids(col, _FULL_CONFIG, [1, 999])
        assert len(data) == 1

    def test_empty_ids(self):
        col = MagicMock()
        data = get_card_data_by_ids(col, _FULL_CONFIG, [])
        assert data == []


# ---------------------------------------------------------------------------
# generate_story — pure story generation logic
# ---------------------------------------------------------------------------


class TestGenerateStory:
    """Tests for the core story generation function."""

    _CARD_DATA = [{"card_id": 1, "word": "apple", "definition": "a fruit",
                    "sentence": "eat an apple", "again_count": "3"}]

    def test_returns_error_on_missing_api_key(self):
        """Should return error when API key is not configured."""
        config = {"llm": {"api_key": ""}}
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config)

        assert story is None
        assert prompt is None
        assert "API key not configured" in error

    def test_returns_error_on_empty_api_key(self):
        """Should return error when API key is empty string."""
        config = {"llm": {}}  # No api_key at all
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config)

        assert story is None
        assert prompt is None
        assert "API key not configured" in error

    def test_returns_error_on_empty_card_data(self):
        """Should return error when card_data is empty."""
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=[])

        assert story is None
        assert prompt is None
        assert "No problematic cards" in error

    @patch("anki_short_story.prompt.render_prompt")
    def test_returns_error_on_invalid_template(self, mock_render):
        """Should return error when prompt template is invalid."""
        mock_render.return_value = None  # Invalid template
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert story is None
        assert prompt is None
        assert "Invalid prompt template" in error

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_returns_error_on_llm_failure(self, mock_render, mock_llm):
        """Should return error when LLM call fails."""
        mock_render.return_value = "rendered prompt"
        mock_llm.return_value = LLMResult(content=None, error=auth_error("openai", 401))  # LLM failed
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert story is None
        assert prompt is not None
        assert prompt.startswith("Here is the list of selected words in XML format:")
        assert prompt.endswith("rendered prompt")
        assert "Authentication failed" in error or "API key" in error

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_returns_story_on_success(self, mock_render, mock_llm):
        """Should return story text and prompt on successful generation."""
        mock_render.return_value = "rendered prompt"
        mock_llm.return_value = LLMResult(content="Once upon a time there was an apple.")
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert story == "Once upon a time there was an apple."
        assert prompt is not None
        assert prompt.startswith("Here is the list of selected words in XML format:")
        assert prompt.endswith("rendered prompt")
        assert error is None
        assert get_last_raw_llm_answer() == "Once upon a time there was an apple."

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_normal_mode_respects_prompt_card_field_selection(self, mock_render, mock_llm):
        """Normal mode should send only the selected fields in the visible XML block."""
        captured: dict = {}
        mock_render.return_value = "rendered prompt"

        def _capture(prompt, llm_config):
            captured["prompt"] = prompt
            captured["llm_config"] = llm_config
            return LLMResult(content="story")

        mock_llm.side_effect = _capture
        config = _with_languages({
            "llm": {
                "api_key": "sk-test",
                "prompt_card_fields": ["definition"],
            }
        })
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert error is None
        assert story == "story"
        assert "<definition>a fruit</definition>" in captured["prompt"]
        assert "<word>apple</word>" not in captured["prompt"]
        assert "<sentence>eat an apple</sentence>" not in captured["prompt"]
        assert "structured_output" not in captured["llm_config"]

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_annotated_mode_raises_completion_budget_floor(self, mock_render, mock_llm):
        """Annotated mode should use a safer completion budget than the plain default."""
        captured: dict = {}
        mock_render.return_value = "short prompt"

        def _capture(prompt, llm_config):
            captured["llm_config"] = llm_config
            return LLMResult(
                content=json.dumps(
                    {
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
                )
            )

        mock_llm.side_effect = _capture
        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {
                "api_key": "sk-test",
                "provider": "openai",
                "model": "gpt-4o-mini",
                "max_tokens": 2000,
            },
        }
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert error is None
        assert story == "Hallo."
        assert captured["llm_config"]["max_tokens"] == _ANNOTATED_MIN_MAX_TOKENS
        assert captured["llm_config"]["structured_output"]["schema"]["type"] == "object"

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_annotated_mode_filters_visible_xml_without_hidden_prompt_card_json(self, mock_render, mock_llm):
        """Annotated mode should filter the shared XML block without appending hidden card JSON."""
        captured: dict = {}
        mock_render.return_value = "short prompt"

        def _capture(prompt, llm_config):
            captured["prompt"] = prompt
            captured["llm_config"] = llm_config
            return LLMResult(
                content=json.dumps(
                    {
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
                )
            )

        mock_llm.side_effect = _capture
        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {
                "api_key": "sk-test",
                "provider": "openai",
                "model": "gpt-4o-mini",
                "max_tokens": 2000,
                "prompt_card_fields": ["definition"],
            },
        }
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert error is None
        assert story == "Hallo."
        assert "<card_id>1</card_id>" in captured["prompt"]
        assert "<definition>a fruit</definition>" in captured["prompt"]
        assert "<word>apple</word>" not in captured["prompt"]
        assert "<sentence>eat an apple</sentence>" not in captured["prompt"]
        assert "Selected cards with authoritative ids" not in captured["prompt"]
        assert captured["llm_config"]["structured_output"]["schema"]["type"] == "object"

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_annotated_mode_persists_visible_cards_for_follow_up_tweaks(self, mock_render, mock_llm):
        """Annotated generation should keep the actual visible cards for later tweak relinking."""
        mock_render.return_value = "short prompt"
        mock_llm.return_value = LLMResult(
            content=json.dumps(
                {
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
            )
        )

        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {
                "api_key": "sk-test",
                "provider": "openai",
                "model": "gpt-4o-mini",
                "max_tokens": 2000,
            },
        }

        story, prompt, error, truncated = generate_story(MagicMock(), config, card_data=self._CARD_DATA)

        assert error is None
        assert story == "Hallo."
        assert get_last_visible_cards() == [
            {
                "card_id": 1,
                "word": "apple",
                "definition": "a fruit",
                "sentence": "eat an apple",
            }
        ]

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_annotated_mode_preserves_large_configured_completion_budget(self, mock_render, mock_llm):
        """Annotated mode should respect a user-configured max_tokens above the auto floor."""
        captured: dict = {}
        mock_render.return_value = "short prompt"

        def _capture(prompt, llm_config):
            captured["llm_config"] = llm_config
            return LLMResult(
                content=json.dumps(
                    {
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
                )
            )

        mock_llm.side_effect = _capture
        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {
                "api_key": "sk-test",
                "provider": "openai",
                "model": "gpt-4o-mini",
                "max_tokens": 16384,
            },
        }
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert error is None
        assert story == "Hallo."
        assert captured["llm_config"]["max_tokens"] == 16384

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_annotated_mode_salvages_response_with_schema_issues(self, mock_render, mock_llm):
        """Strict-schema issues should not fail generation when the payload is salvageable."""
        mock_render.return_value = "short prompt"
        payload = {
            "paragraphs": [
                {
                    "sentences": [
                        {
                            "original": "Hallo.",
                            "translation": "Hello.",
                            "tokens": [
                                {
                                    "word": "Hallo",
                                    "translation": None,
                                    "pos": "BROKEN",
                                    "lemma": None,
                                    "ipa": None,
                                    "group": None,
                                    "card_id": None,
                                    "space_after": False,
                                    "extra": "ignored",
                                },
                                {"word": ".", "pos": "PUNCT"},
                            ],
                            "groups": [],
                        }
                    ]
                }
            ]
        }
        mock_llm.return_value = LLMResult(content=json.dumps(payload))
        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {
                "api_key": "sk-test",
                "provider": "openai",
                "model": "gpt-4o-mini",
                "max_tokens": 2000,
            },
        }
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert error is None
        assert story == "Hallo."

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_annotated_mode_retries_once_on_truncation(self, mock_render, mock_llm):
        """Annotated mode should retry once with a larger budget when JSON is cut off."""
        mock_render.return_value = "short prompt"
        budgets: list[int] = []
        full_response = json.dumps(
            {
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
        )

        def _capture(prompt, llm_config):
            budgets.append(llm_config["max_tokens"])
            if len(budgets) == 1:
                return LLMResult(content='{"paragraphs":[', truncated=True)
            return LLMResult(content=full_response, truncated=False)

        mock_llm.side_effect = _capture
        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {
                "api_key": "sk-test",
                "provider": "openai",
                "model": "gpt-4o-mini",
                "max_tokens": 2000,
            },
        }
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert error is None
        assert story == "Hallo."
        assert budgets == [_ANNOTATED_MIN_MAX_TOKENS, _ANNOTATED_RETRY_MIN_MAX_TOKENS]

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_annotated_mode_reports_token_limit_when_retry_still_truncates(self, mock_render, mock_llm):
        """Annotated truncation should explain the real cause instead of reporting generic invalid JSON."""
        mock_render.return_value = "short prompt"
        mock_llm.side_effect = [
            LLMResult(content='{"paragraphs":[', truncated=True),
            LLMResult(content='{"paragraphs":[{"sentences":[', truncated=True),
        ]
        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {
                "api_key": "sk-test",
                "provider": "openai",
                "model": "gpt-4o-mini",
                "max_tokens": 2000,
            },
        }
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert story is None
        assert "cut off by the token limit" in error
        assert truncated is True

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_fallback_queries_with_config_defaults(self, mock_extract, mock_render, mock_llm):
        """When card_data is None, should query using config defaults."""
        mock_extract.return_value = ([{"card_id": 1, "word": "apple"}], [])
        mock_render.return_value = "prompt"
        mock_llm.return_value = LLMResult(content="story")
        config = _with_languages({
            "llm": {"api_key": "sk-test"},
            "card_selection": {"strategy": "most_fails_hards", "days_back": 6, "suspended": "include"},
        })
        col = MagicMock()

        generate_story(col, config, deck_id=42)

        mock_extract.assert_called_once()
        call_kwargs = mock_extract.call_args[1]
        assert call_kwargs["strategy"] == "most_fails_hards"
        assert call_kwargs["days_back"] == 6
        assert call_kwargs["suspended"] == "include"
        assert call_kwargs["deck_id"] == 42


# ---------------------------------------------------------------------------
# generate_story — randomize_order setting
# ---------------------------------------------------------------------------


class TestGenerateStoryRandomizeOrder:
    """Tests for the randomize_order config option."""

    _CARD_DATA = [
        {"card_id": i, "word": f"w{i}", "definition": f"d{i}",
         "sentence": f"s{i}", "again_count": "1"}
        for i in range(10)
    ]

    @patch("random.shuffle")
    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_shuffles_when_enabled(self, mock_render, mock_llm, mock_shuffle):
        """When randomize_order is true, random.shuffle is called on the card list."""
        mock_render.return_value = "prompt"
        mock_llm.return_value = LLMResult(content="story")
        config = _with_languages({
            "llm": {"api_key": "sk-test"},
            "card_selection": {"randomize_order": True},
        })
        col = MagicMock()
        card_data = list(self._CARD_DATA)

        generate_story(col, config, card_data=card_data)

        mock_shuffle.assert_called_once()
        # The argument passed to shuffle must be the card list
        assert mock_shuffle.call_args[0][0] == card_data

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_preserves_order_when_disabled(self, mock_render, mock_llm):
        """When randomize_order is false (default), order is preserved."""
        mock_render.return_value = "prompt"
        captured: dict = {}

        def _capture(prompt, _llm_config):
            captured["prompt"] = prompt
            return LLMResult(content="story")

        mock_llm.side_effect = _capture
        config = _with_languages({
            "llm": {"api_key": "sk-test"},
            "card_selection": {"randomize_order": False},
        })
        col = MagicMock()

        generate_story(col, config, card_data=list(self._CARD_DATA))

        words = [
            line.strip()[6:-7]
            for line in captured["prompt"].split("<cards>", 1)[1].split("</cards>", 1)[0].splitlines()
            if "<word>" in line
        ]
        assert words == [f"w{i}" for i in range(10)]

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_preserves_order_by_default(self, mock_render, mock_llm):
        """When randomize_order is not in config, order is preserved."""
        mock_render.return_value = "prompt"
        captured: dict = {}

        def _capture(prompt, _llm_config):
            captured["prompt"] = prompt
            return LLMResult(content="story")

        mock_llm.side_effect = _capture
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        col = MagicMock()

        generate_story(col, config, card_data=list(self._CARD_DATA))

        words = [
            line.strip()[6:-7]
            for line in captured["prompt"].split("<cards>", 1)[1].split("</cards>", 1)[0].splitlines()
            if "<word>" in line
        ]
        assert words == [f"w{i}" for i in range(10)]

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_does_not_mutate_original_card_data(self, mock_render, mock_llm):
        """Shuffle should not modify the original card_data list."""
        mock_render.return_value = "prompt"
        mock_llm.return_value = LLMResult(content="story")
        config = _with_languages({
            "llm": {"api_key": "sk-test"},
            "card_selection": {"randomize_order": True},
        })
        col = MagicMock()
        original = list(self._CARD_DATA)
        original_ids = [c["card_id"] for c in original]

        generate_story(col, config, card_data=original)

        assert [c["card_id"] for c in original] == original_ids


# ---------------------------------------------------------------------------
# refine_story — story refinement via conversation history
# ---------------------------------------------------------------------------


class TestRefineStory:
    """Tests for the story refinement function."""

    def test_returns_error_on_missing_api_key(self):
        """Should return error when API key is not configured."""
        config = {"llm": {"api_key": ""}}
        conversation = [
            {"role": "user", "content": "prompt"},
            {"role": "assistant", "content": "story"},
        ]

        story, conv, error, truncated = refine_story(config, conversation, "Make it shorter")

        assert story is None
        assert conv is None
        assert "API key not configured" in error

    @patch("anki_short_story.llm.call_llm_v2")
    def test_returns_error_on_llm_failure(self, mock_llm):
        """Should return error when LLM call fails."""
        mock_llm.return_value = LLMResult(content=None, error=auth_error("openai", 401))
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        conversation = [
            {"role": "user", "content": "prompt"},
            {"role": "assistant", "content": "story"},
        ]

        story, conv, error, truncated = refine_story(config, conversation, "Make it shorter")

        assert story is None
        assert conv is None
        assert "Authentication failed" in error or "API key" in error

    @patch("anki_short_story.llm.call_llm_v2")
    def test_returns_refined_story_on_success(self, mock_llm):
        """Should return refined story text on success."""
        mock_llm.return_value = LLMResult(content="A shorter story.")
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        conversation = [
            {"role": "user", "content": "prompt"},
            {"role": "assistant", "content": "original story"},
        ]

        story, conv, error, truncated = refine_story(config, conversation, "Make it shorter")

        assert story == "A shorter story."
        assert error is None
        assert get_last_raw_llm_answer() == "A shorter story."

    @patch("anki_short_story.llm.call_llm_v2")
    def test_appends_tweak_to_conversation(self, mock_llm):
        """Should send conversation + tweak prompt to LLM."""
        captured_messages = []

        def capture_call(messages, config):
            # Capture a snapshot of messages at call time (before mutation)
            captured_messages.extend(list(messages))
            return LLMResult(content="refined")

        mock_llm.side_effect = capture_call
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        conversation = [
            {"role": "user", "content": "original prompt"},
            {"role": "assistant", "content": "original story"},
        ]

        refine_story(config, conversation, "Make it shorter")

        assert len(captured_messages) == 3
        assert captured_messages[2] == {"role": "user", "content": "Make it shorter"}

    @patch("anki_short_story.llm.call_llm_v2")
    def test_returns_updated_conversation_with_response(self, mock_llm):
        """Should return conversation with tweak + assistant response appended."""
        mock_llm.return_value = LLMResult(content="refined story")
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        conversation = [
            {"role": "user", "content": "original prompt"},
            {"role": "assistant", "content": "original story"},
        ]

        story, conv, error, truncated = refine_story(config, conversation, "Make it shorter")

        assert len(conv) == 4
        assert conv[0] == {"role": "user", "content": "original prompt"}
        assert conv[1] == {"role": "assistant", "content": "original story"}
        assert conv[2] == {"role": "user", "content": "Make it shorter"}
        assert conv[3] == {"role": "assistant", "content": "refined story"}

    @patch("anki_short_story.llm.call_llm_v2")
    def test_does_not_mutate_original_conversation(self, mock_llm):
        """Should not modify the original conversation list."""
        mock_llm.return_value = LLMResult(content="refined")
        config = _with_languages({"llm": {"api_key": "sk-test"}})
        conversation = [
            {"role": "user", "content": "prompt"},
            {"role": "assistant", "content": "story"},
        ]
        original_len = len(conversation)

        refine_story(config, conversation, "tweak")

        assert len(conversation) == original_len

    @patch("anki_short_story.llm.call_llm_v2")
    def test_annotated_mode_adds_structured_output_to_refine_call(self, mock_llm):
        """Annotated tweaks should request structured output from the provider."""
        captured: dict = {}
        annotated_response = json.dumps(
            {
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
        )

        def _capture(messages, llm_config):
            captured["messages"] = json.loads(json.dumps(messages))
            captured["llm_config"] = llm_config
            return LLMResult(content=annotated_response)

        mock_llm.side_effect = _capture
        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {
                "api_key": "sk-test",
                "provider": "openai",
                "model": "gpt-4o-mini",
            },
        }
        conversation = [
            {
                "role": "user",
                "content": "annotated prompt",
                "visible_cards": [
                    {
                        "card_id": 1,
                        "word": "Hallo",
                        "definition": "hello",
                        "sentence": "Hallo.",
                    }
                ],
            },
            {"role": "assistant", "content": "plain story"},
        ]

        story, conv, error, truncated = refine_story(config, conversation, "Make it shorter")

        assert error is None
        assert story == "Hallo."
        assert captured["llm_config"]["structured_output"]["schema"]["type"] == "object"
        assert captured["messages"][0] == {"role": "user", "content": "annotated prompt"}
        assert captured["messages"][-1] == {"role": "user", "content": "Make it shorter"}
        assert conv[-1] == {"role": "assistant", "content": "Hallo."}
        assert conv[0]["visible_cards"][0]["card_id"] == 1

    @patch("anki_short_story.llm.call_llm_v2")
    def test_annotated_refine_retries_once_on_truncation(self, mock_llm):
        """Annotated tweaks should retry once with a larger completion budget on truncation."""
        budgets: list[int] = []
        full_response = json.dumps(
            {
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
        )

        def _capture(messages, llm_config):
            budgets.append(llm_config["max_tokens"])
            if len(budgets) == 1:
                return LLMResult(content='{"paragraphs":[', truncated=True)
            return LLMResult(content=full_response, truncated=False)

        mock_llm.side_effect = _capture
        config = {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "llm": {
                "api_key": "sk-test",
                "provider": "openai",
                "model": "gpt-4o-mini",
                "max_tokens": 2000,
            },
        }
        conversation = [
            {
                "role": "user",
                "content": "annotated prompt",
                "visible_cards": [
                    {
                        "card_id": 1,
                        "word": "Hallo",
                        "definition": "hello",
                        "sentence": "Hallo.",
                    }
                ],
            },
            {"role": "assistant", "content": "plain story"},
        ]

        story, conv, error, truncated = refine_story(config, conversation, "Make it shorter")

        assert error is None
        assert story == "Hallo."
        assert budgets == [_ANNOTATED_MIN_MAX_TOKENS, _ANNOTATED_RETRY_MIN_MAX_TOKENS]


# ---------------------------------------------------------------------------
# get_card_data_by_ids - empty results logging
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# build_variable_context — random variable value selection
# ---------------------------------------------------------------------------


class TestBuildVariableContext:
    """Tests for build_variable_context()."""

    def test_returns_one_value_per_variable(self):
        config = {
            "prompt_variables": [
                {"name": "Genre", "values": ["comedy", "drama"]},
                {"name": "Protagonist", "values": ["Anna"]},
            ]
        }
        ctx = build_variable_context(config)
        assert "Genre" in ctx
        assert ctx["Genre"] in ("comedy", "drama")
        assert "Protagonist" in ctx
        assert ctx["Protagonist"] == "Anna"

    def test_skips_variables_with_empty_values(self):
        config = {
            "prompt_variables": [
                {"name": "Empty", "values": []},
                {"name": "Genre", "values": ["comedy"]},
            ]
        }
        ctx = build_variable_context(config)
        assert "Empty" not in ctx
        assert "Genre" in ctx

    def test_returns_empty_dict_when_no_variables(self):
        config = {"prompt_variables": []}
        ctx = build_variable_context(config)
        assert ctx == {}

    def test_returns_empty_dict_when_key_missing(self):
        config = {}
        ctx = build_variable_context(config)
        assert ctx == {}

    def test_randomness_across_calls(self):
        """With multiple values, different ones should be chosen across many calls."""
        config = {
            "prompt_variables": [
                {"name": "Mood", "values": ["tense", "comedic", "romantic", "tragic"]},
            ]
        }
        values_seen = set()
        for _ in range(50):
            ctx = build_variable_context(config)
            values_seen.add(ctx["Mood"])
        assert len(values_seen) > 1, "Expected different values to be chosen randomly"


# ---------------------------------------------------------------------------
# render_prompt_preview — template rendering with variable substitution
# ---------------------------------------------------------------------------


class TestRenderPromptPreview:
    """Tests for render_prompt_preview()."""

    def test_renders_with_variable_values(self):
        template = "Genre: {{ Genre }}"
        config = {
            "prompt_variables": [{"name": "Genre", "values": ["comedy"], "use_in_prompt": False}],
            "llm": {"prompt_card_fields": ["word", "sentence"]},
        }
        rendered, choices = render_prompt_preview(template, config)
        assert rendered is not None
        assert "comedy" in rendered
        assert "<cards>" in rendered
        assert choices == {"Genre": "comedy"}

    def test_returns_none_for_invalid_template(self):
        template = "{% if True %}"  # missing endif
        rendered, choices = render_prompt_preview(template, {"prompt_variables": [], "llm": {}})
        assert rendered is None

    def test_empty_variables_works(self):
        template = "Tell a short story."
        rendered, choices = render_prompt_preview(template, {"prompt_variables": [], "llm": {}})
        assert rendered is not None
        assert "<cards>" in rendered
        assert choices == {}

    def test_variable_with_single_value_always_chosen(self):
        template = "{{ Protagonist }}"
        config = {"prompt_variables": [{"name": "Protagonist", "values": ["Helga"], "use_in_prompt": False}], "llm": {}}
        rendered, choices = render_prompt_preview(template, config)
        assert rendered is not None
        assert "Helga" in rendered
        assert choices == {"Protagonist": "Helga"}

    def test_choices_match_rendered_text(self):
        """The choices returned must be the same values used in rendering."""
        template = "{{ Mood }}"
        config = {"prompt_variables": [{"name": "Mood", "values": ["happy", "sad", "tense"], "use_in_prompt": False}], "llm": {}}
        rendered, choices = render_prompt_preview(template, config)
        assert rendered is not None
        assert choices["Mood"] in rendered

    def test_appends_active_variable_block_after_instructions(self):
        template = "Keep it focused on {{ Main_Subject }}."
        config = {
            "prompt_variables": [
                {"name": "Main Subject", "values": ["a missed meeting"], "use_in_prompt": True},
                {"name": "Vibe", "values": ["calm"], "use_in_prompt": False},
            ],
            "llm": {"prompt_card_fields": ["word"]},
        }
        rendered, choices = render_prompt_preview(template, config)

        assert rendered is not None
        assert rendered.endswith(
            "Keep it focused on a missed meeting.\n\n"
            "Additional story directions from selected prompt variables:\n"
            "- Main Subject: a missed meeting"
        )
        assert choices == {
            "Main Subject": "a missed meeting",
            "Vibe": "calm",
        }

    def test_preview_renders_language_variables_in_normal_mode(self):
        template = "Write in {{ target_language }} and explain in {{ translation_language }}."
        rendered, choices = render_prompt_preview(
            template,
            {
                "target_language": "German",
                "translation_language": "English",
                "prompt_variables": [],
                "llm": {"prompt_card_fields": ["word"]},
            },
        )

        assert rendered is not None
        assert "Write in German and explain in English." in rendered
        assert choices == {}


# ---------------------------------------------------------------------------
# generate_story — variable context wired in
# ---------------------------------------------------------------------------


class TestGenerateStoryWithVariables:
    """generate_story() passes variable context into render_prompt()."""

    _CARD_DATA = [{"card_id": 1, "word": "apple", "definition": "a fruit",
                   "sentence": "eat an apple", "again_count": "3"}]

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_passes_variable_context_to_render_prompt(self, mock_render, mock_llm):
        mock_render.return_value = "rendered"
        mock_llm.return_value = LLMResult(content="story")
        config = _with_languages({
            "llm": {"api_key": "sk-test", "prompt_template": "{{ Genre }}"},
            "prompt_variables": [{"name": "Genre", "values": ["comedy"], "use_in_prompt": False}],
        })
        col = MagicMock()

        generate_story(col, config, card_data=self._CARD_DATA)

        # render_prompt should have been called with extra_context containing Genre
        call_args = mock_render.call_args
        extra_context = call_args[1].get("extra_context") or (call_args[0][2] if len(call_args[0]) > 2 else None)
        assert extra_context is not None
        assert "Genre" in extra_context
        assert extra_context["Genre"] == "comedy"
        assert call_args[0][0] == []


# ---------------------------------------------------------------------------
# get_cards_for_story_with_strategy
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# generate_story / refine_story — max_prompt_tokens enforcement
# ---------------------------------------------------------------------------


class TestMaxPromptTokens:
    """Tests for max_prompt_tokens limit enforcement."""

    _CARD_DATA = [{"card_id": 1, "word": "apple", "definition": "a fruit",
                    "sentence": "eat an apple", "again_count": "3"}]

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_generate_story_prompt_under_token_limit(self, mock_render, mock_llm):
        """When prompt is under the token limit, LLM call proceeds normally."""
        mock_render.return_value = "short prompt"  # 12 chars → ~3 tokens
        mock_llm.return_value = LLMResult(content="A story about an apple.")
        config = _with_languages({"llm": {"api_key": "sk-test", "max_prompt_tokens": 20000}})
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert story == "A story about an apple."
        assert error is None
        mock_llm.assert_called_once()

    @patch("anki_short_story.prompt.render_prompt")
    def test_generate_story_prompt_over_token_limit(self, mock_render):
        """When prompt exceeds token limit, should return error without calling LLM."""
        # 400 chars → ~100 tokens, limit set to 50
        mock_render.return_value = "x" * 400
        config = _with_languages({"llm": {"api_key": "sk-test", "max_prompt_tokens": 50}})
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert story is None
        assert prompt is not None
        assert prompt.endswith("x" * 400)
        assert "Prompt too long" in error
        assert "limit: 50" in error
        assert "50" in error
        assert truncated is False

    @patch("anki_short_story.llm.call_llm_v2")
    def test_refine_story_conversation_over_token_limit(self, mock_llm):
        """When conversation exceeds token limit, should return error."""
        config = _with_languages({"llm": {"api_key": "sk-test", "max_prompt_tokens": 50}})
        # 800 chars total → ~200 tokens, limit 50
        conversation = [
            {"role": "user", "content": "x" * 400},
            {"role": "assistant", "content": "y" * 400},
        ]

        story, conv, error, truncated = refine_story(config, conversation, "tweak")

        assert story is None
        assert conv is None
        assert "Conversation too long" in error
        assert truncated is False
        mock_llm.assert_not_called()

    @patch("anki_short_story.llm.call_llm_v2")
    @patch("anki_short_story.prompt.render_prompt")
    def test_generate_story_uses_default_when_max_prompt_tokens_missing(self, mock_render, mock_llm):
        """When max_prompt_tokens is not in config, default 20000 is used."""
        # 40000 chars → ~10000 tokens, under default 20000 → should proceed
        mock_render.return_value = "x" * 40000
        mock_llm.return_value = LLMResult(content="story")
        config = _with_languages({"llm": {"api_key": "sk-test"}})  # no max_prompt_tokens
        col = MagicMock()

        story, prompt, error, truncated = generate_story(col, config, card_data=self._CARD_DATA)

        assert story == "story"
        assert error is None
        mock_llm.assert_called_once()


from anki_short_story.story_service import get_cards_for_story_with_strategy


class TestGetCardsForStoryWithStrategy:
    """get_cards_for_story_with_strategy() forwards params correctly."""

    _BASE_CONFIG = {
        "mappings": {"100": {"target_word": "Word", "definition": "Def", "target_sentence": "Sent"}},
        "card_selection": {"limit": 5},
    }
    _FAKE_CARDS = [{"card_id": 1, "word": "apple", "definition": "a fruit",
                    "sentence": "eat an apple", "again_count": "1"}]

    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_passes_correct_strategy(self, mock_extract):
        mock_extract.return_value = (self._FAKE_CARDS, [])
        col = MagicMock()

        get_cards_for_story_with_strategy(col, self._BASE_CONFIG, "hardest", 0, "exclude")

        assert mock_extract.call_args[1]["strategy"] == "hardest"

    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_passes_correct_days_back(self, mock_extract):
        mock_extract.return_value = (self._FAKE_CARDS, [])
        col = MagicMock()

        get_cards_for_story_with_strategy(col, self._BASE_CONFIG, "most_fails", 3, "exclude")

        assert mock_extract.call_args[1]["days_back"] == 3

    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_passes_correct_suspended_filter(self, mock_extract):
        mock_extract.return_value = (self._FAKE_CARDS, [])
        col = MagicMock()

        get_cards_for_story_with_strategy(col, self._BASE_CONFIG, "most_fails", 0, "only")

        assert mock_extract.call_args[1]["suspended"] == "only"

    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_passes_deck_id(self, mock_extract):
        mock_extract.return_value = (self._FAKE_CARDS, [])
        col = MagicMock()

        get_cards_for_story_with_strategy(col, self._BASE_CONFIG, "most_fails", 0, "exclude", deck_id=42)

        assert mock_extract.call_args[1]["deck_id"] == 42

    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_returns_cards_and_unmapped(self, mock_extract):
        unmapped = ["UnknownType"]
        mock_extract.return_value = (self._FAKE_CARDS, unmapped)
        col = MagicMock()

        cards, returned_unmapped = get_cards_for_story_with_strategy(
            col, self._BASE_CONFIG, "most_fails", 0, "exclude"
        )

        assert cards == self._FAKE_CARDS
        assert returned_unmapped == unmapped

    @patch("anki_short_story.card_strategies.is_fsrs_enabled")
    @patch("anki_short_story.card_strategies.has_cards_by_strategy")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_no_cards_calls_has_cards_by_strategy(self, mock_extract, mock_has, mock_fsrs):
        mock_extract.return_value = ([], [])
        mock_has.return_value = False
        mock_fsrs.return_value = False
        col = MagicMock()

        cards, _ = get_cards_for_story_with_strategy(
            col, self._BASE_CONFIG, "most_fails", 0, "exclude", deck_id=1
        )

        assert cards == []
        mock_has.assert_called_once()

    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_uses_limit_override_when_provided(self, mock_extract):
        mock_extract.return_value = (self._FAKE_CARDS, [])
        col = MagicMock()

        get_cards_for_story_with_strategy(
            col, self._BASE_CONFIG, "most_fails", 0, "exclude", limit=3,
        )

        assert mock_extract.call_args[1]["limit"] == 3

    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_uses_config_limit_when_override_is_none(self, mock_extract):
        mock_extract.return_value = (self._FAKE_CARDS, [])
        col = MagicMock()

        get_cards_for_story_with_strategy(
            col, self._BASE_CONFIG, "most_fails", 0, "exclude",
        )

        assert mock_extract.call_args[1]["limit"] == 5  # from _BASE_CONFIG

    @patch("anki_short_story.card_strategies.is_fsrs_enabled")
    @patch("anki_short_story.card_strategies.has_cards_by_strategy")
    @patch("anki_short_story.card_strategies.extract_card_data_by_strategy")
    def test_fsrs_strategy_no_cards_checks_fsrs_enabled(self, mock_extract, mock_has, mock_fsrs):
        mock_extract.return_value = ([], [])
        mock_has.return_value = True
        mock_fsrs.return_value = False
        col = MagicMock()

        cards, _ = get_cards_for_story_with_strategy(
            col, self._BASE_CONFIG, "hardest", 0, "exclude", deck_id=1
        )

        assert cards == []
        mock_fsrs.assert_called_once()
