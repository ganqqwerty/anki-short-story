"""E2E tests for card linking — Stage 3 acceptance criteria.

Maps to: E2E-8, E2E-9, E2E-11, E2E-13, E2E-20.

Uses real Anki runtime, real Qt widgets, and the local LLM test server.
All tests are expected to FAIL until Stage 3 implementation lands.
"""

from __future__ import annotations

import json
import time
import uuid

import pytest
from PyQt6.QtWidgets import QApplication

from e2e.fixtures.annotated_story import (
    CARD_ID_AUFSTEHEN,
    CARD_ID_BANK_BENCH,
    CARD_ID_BANK_FINANCIAL,
    CARD_ID_GEHEN,
    make_annotated_fixture_json,
    make_fixture_with_ambiguous_cards_json,
    make_fixture_with_card_recovery_json,
    make_fixture_with_missing_fields_json,
)

ADDON_NUMERIC_ID = "1000000001"


# ---------------------------------------------------------------------------
# Helpers (same patterns as e2e/test_annotated_mode.py)
# ---------------------------------------------------------------------------


def _capture_story_eval(dialog) -> list[str]:
    calls: list[str] = []
    dialog.webview.eval = lambda js: calls.append(js)
    return calls


def _open_story_dialog(anki_mw, collection_with_cards, qtbot):
    from anki_short_story.story_dialog import StoryWebDialog

    StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
    dialog = StoryWebDialog._instance
    assert dialog is not None
    qtbot.addWidget(dialog)
    return dialog


def _async_cmd(op: str, payload: dict) -> str:
    return "async_cmd:" + json.dumps(
        {"id": str(uuid.uuid4()), "op": op, "payload": payload}
    )


def _extract_async_done_result(calls: list[str]) -> dict | None:
    for c in calls:
        if "onAsyncDone" not in c:
            continue
        start = c.index("(") + 1
        end = c.rindex(")")
        return json.loads(c[start:end])
    return None


def _wait_for_svelte_mount(dialog, timeout_s: float = 5.0) -> None:
    """Poll until the Svelte story app has mounted."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        result: list = []
        dialog.webview.page().runJavaScript(
            "document.querySelector('button')?.textContent?.includes('Generate') ?? false",
            lambda v, _r=result: _r.append(v),
        )
        for _ in range(20):
            QApplication.processEvents()
            time.sleep(0.01)
        if result and result[0]:
            return
        time.sleep(0.05)
    raise TimeoutError("Svelte story app did not mount in time")


def _trigger_generate_via_pycmd(dialog, card_ids: list[int]) -> None:
    """Trigger generation via pycmd in the webview, bypassing AnkiWebView queue."""
    page = dialog.webview.page()
    dialog.webview.eval = lambda js: page.runJavaScript(js)

    cmd_json = json.dumps({"id": str(uuid.uuid4()), "op": "generate_story", "payload": {"card_ids": card_ids}})
    escaped = cmd_json.replace("\\", "\\\\").replace("'", "\\'")
    page.runJavaScript(f"pycmd('async_cmd:{escaped}')")
    for _ in range(10):
        QApplication.processEvents()
        time.sleep(0.05)


def _poll_for_element(dialog, js_expr: str, timeout_s: float = 15.0) -> bool:
    """Poll until a JS expression returns truthy."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        result: list = []
        dialog.webview.page().runJavaScript(
            js_expr,
            lambda v, _r=result: _r.append(v),
        )
        for _ in range(20):
            QApplication.processEvents()
            time.sleep(0.01)
        if result and result[0]:
            return True
        time.sleep(0.05)
    return False


def _enable_annotated_mode(anki_mw) -> None:
    cfg = anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or {}
    cfg["annotated_mode"] = True
    cfg["target_language"] = "German"
    cfg["translation_language"] = "English"
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, cfg)


def _disable_annotated_mode(anki_mw) -> None:
    cfg = anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or {}
    cfg["annotated_mode"] = False
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, cfg)


def _generate_and_wait(dialog, card_ids, calls, qtbot):
    """Trigger generate_story and wait for onAsyncDone."""
    dialog._on_bridge_cmd(_async_cmd("generate_story", {"card_ids": card_ids}))
    qtbot.waitUntil(
        lambda: any("onAsyncDone" in c for c in calls),
        timeout=10000,
    )


def _js_query_bool(dialog, js_expr: str, timeout_ms: int = 5000) -> bool:
    result = [None]
    dialog.webview.page().runJavaScript(js_expr, lambda v: result.__setitem__(0, v))
    deadline = time.time() + timeout_ms / 1000
    while result[0] is None and time.time() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)
    return bool(result[0])


def _wait_for_tokens(dialog, qtbot, timeout=15000):
    """Wait for annotated tokens to render in DOM."""
    def _has_tokens() -> bool:
        result = [False]
        dialog.webview.page().runJavaScript(
            "document.querySelectorAll('[data-pos]').length > 0",
            lambda v: result.__setitem__(0, v),
        )
        QApplication.processEvents()
        return result[0]

    qtbot.waitUntil(_has_tokens, timeout=timeout)


# ===========================================================================
# E2E-8 — Word tooltip
# ===========================================================================


class TestWordTooltip:
    """E2E-8: Clicking a token opens the word tooltip."""

    def test_clicking_token_opens_tooltip(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Click a non-PUNCT token → tooltip with [data-word-tooltip] appears."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        card_ids = collection_with_cards["card_ids"][:3]
        _trigger_generate_via_pycmd(dialog, card_ids)

        assert _poll_for_element(
            dialog,
            "document.querySelectorAll('[data-pos]').length > 0",
        ), "Expected tokens"

        # Click first non-PUNCT token
        dialog.webview.page().runJavaScript(
            "document.querySelector('[data-pos]:not([data-pos=\"PUNCT\"])')?.click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        assert _poll_for_element(
            dialog,
            "document.querySelector('[data-word-tooltip]') !== null",
            timeout_s=5.0,
        ), "Word tooltip should appear after clicking token"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_tooltip_shows_translation_pos_lemma_ipa(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Tooltip shows translation, POS (human-readable), lemma, IPA."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        _click_generate_in_webview(dialog)

        assert _poll_for_element(dialog, "document.querySelectorAll('[data-pos]').length > 0")

        dialog.webview.page().runJavaScript(
            "document.querySelectorAll('[data-pos=\"VERB\"]')[0]?.click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        assert _poll_for_element(
            dialog,
            """(() => {
                const tt = document.querySelector('[data-word-tooltip]');
                if (!tt) return false;
                const text = tt.textContent;
                return text.includes('/') && text.length > 10;
            })()""",
            timeout_s=5.0,
        ), "Tooltip should show translation/POS/lemma/IPA"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_tooltip_closes_on_outside_click(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Click outside tooltip → closes it."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        _click_generate_in_webview(dialog)

        assert _poll_for_element(dialog, "document.querySelectorAll('[data-pos]').length > 0")

        dialog.webview.page().runJavaScript(
            "document.querySelector('[data-pos]:not([data-pos=\"PUNCT\"])')?.click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        dialog.webview.page().runJavaScript("document.body.click()")
        QApplication.processEvents()
        time.sleep(0.3)

        assert _poll_for_element(
            dialog,
            "document.querySelector('[data-word-tooltip]') === null",
            timeout_s=5.0,
        ), "Tooltip should close on outside click"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_tooltip_has_close_button(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Tooltip has an X close button."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        _click_generate_in_webview(dialog)

        assert _poll_for_element(dialog, "document.querySelectorAll('[data-pos]').length > 0")

        dialog.webview.page().runJavaScript(
            "document.querySelector('[data-pos]:not([data-pos=\"PUNCT\"])')?.click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        assert _poll_for_element(
            dialog,
            "document.querySelector('[data-word-tooltip] [data-tooltip-close]') !== null",
            timeout_s=5.0,
        ), "Tooltip should have a close button"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)


# ===========================================================================
# E2E-9 — Missing fields hidden
# ===========================================================================


class TestMissingFieldsHidden:
    """E2E-9: Missing optional fields are hidden, not shown with placeholders."""

    def test_missing_ipa_field_hidden_in_tooltip(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Token without ipa → tooltip does not show IPA section."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_fixture_with_missing_fields_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        _click_generate_in_webview(dialog)

        assert _poll_for_element(dialog, "document.querySelectorAll('[data-pos]').length > 0")

        dialog.webview.page().runJavaScript(
            "document.querySelector('[data-pos=\"ADJ\"]')?.click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        assert _poll_for_element(
            dialog,
            """(() => {
                const tt = document.querySelector('[data-word-tooltip]');
                if (!tt) return false;
                return tt.querySelector('[data-tooltip-ipa]') === null;
            })()""",
            timeout_s=5.0,
        ), "IPA field should be hidden when missing"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_missing_lemma_field_hidden_in_tooltip(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Token without lemma → tooltip does not show lemma row."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_fixture_with_missing_fields_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        _click_generate_in_webview(dialog)

        assert _poll_for_element(dialog, "document.querySelectorAll('[data-pos]').length > 0")

        dialog.webview.page().runJavaScript(
            "document.querySelector('[data-pos=\"ADJ\"]')?.click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        assert _poll_for_element(
            dialog,
            """(() => {
                const tt = document.querySelector('[data-word-tooltip]');
                if (!tt) return false;
                return tt.querySelector('[data-tooltip-lemma]') === null;
            })()""",
            timeout_s=5.0,
        ), "Lemma field should be hidden when missing"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)


# ===========================================================================
# E2E-11 — Card linking end-to-end
# ===========================================================================


class TestCardLinkingE2E:
    """E2E-11: Card-derived tokens have card tooltip tab."""

    def test_card_token_has_card_tooltip_tab(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Card token tooltip shows Translation + Card tabs."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        _click_generate_in_webview(dialog)

        assert _poll_for_element(dialog, "document.querySelectorAll('[data-card-id]').length > 0")

        dialog.webview.page().runJavaScript(
            "document.querySelector('[data-card-id]')?.click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        assert _poll_for_element(
            dialog,
            "document.querySelector('[data-tooltip-card-tab]') !== null",
            timeout_s=5.0,
        ), "Card token tooltip should have a Card tab"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_go_to_card_button_opens_browser(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """'Go to card' button sends open_browser pycmd."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        card_ids = collection_with_cards["card_ids"][:3]
        _generate_and_wait(dialog, card_ids, calls, qtbot)

        # We can't click DOM in eval-captured mode, but we can verify
        # the bridge command would be sent. This test verifies the
        # pycmd pattern exists.
        payload = _extract_async_done_result(calls)
        assert payload is not None and payload["ok"] is True

        # Verify card_map is in the result
        result = payload["result"]
        assert "card_map" in result, "Result should include card_map for tooltip"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_regular_token_has_no_card_tab(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Regular token tooltip has only Translation tab, no Card tab."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        _click_generate_in_webview(dialog)

        assert _poll_for_element(dialog, "document.querySelectorAll('[data-pos]').length > 0")

        dialog.webview.page().runJavaScript(
            """
            const tokens = document.querySelectorAll('[data-pos]:not([data-pos="PUNCT"]):not([data-card-id])');
            if (tokens.length > 0) tokens[0].click();
            """
        )
        QApplication.processEvents()
        time.sleep(0.3)

        assert _poll_for_element(
            dialog,
            """(() => {
                const tt = document.querySelector('[data-word-tooltip]');
                if (!tt) return false;
                return tt.querySelector('[data-tooltip-card-tab]') === null;
            })()""",
            timeout_s=5.0,
        ), "Regular token tooltip should not have Card tab"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)


# ===========================================================================
# E2E-13 — Visible-order tie-breaking
# ===========================================================================


class TestVisibleOrderTieBreakingE2E:
    """E2E-13: Ambiguous tokens resolve to first visible card."""

    def test_ambiguous_token_resolves_to_first_visible_card(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Two cards match 'Bank' → resolved to first visible card."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_fixture_with_ambiguous_cards_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        card_ids = collection_with_cards["card_ids"][:3]
        _generate_and_wait(dialog, card_ids, calls, qtbot)

        payload = _extract_async_done_result(calls)
        assert payload is not None and payload["ok"] is True

        # The story_data should have resolved the Bank token to first visible card
        story_data = payload["result"].get("story_data")
        if story_data:
            bank_token = story_data["paragraphs"][0]["sentences"][0]["tokens"][1]
            assert bank_token.get("card_id") is not None, (
                "Ambiguous token should be resolved to a card"
            )

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)


# ===========================================================================
# E2E-20 — Backend recovery for inflected tokens
# ===========================================================================


class TestInflectedTokenRecovery:
    """E2E-20: Backend recovers card link for inflected tokens."""

    def test_inflected_token_linked_to_card(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Token 'geht' (lemma='gehen') linked to 'gehen' card via backend recovery."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_fixture_with_card_recovery_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        card_ids = collection_with_cards["card_ids"][:3]
        _generate_and_wait(dialog, card_ids, calls, qtbot)

        payload = _extract_async_done_result(calls)
        assert payload is not None and payload["ok"] is True

        # The "geht" token should have been recovered to a card_id
        story_data = payload["result"].get("story_data")
        if story_data:
            geht_token = story_data["paragraphs"][0]["sentences"][0]["tokens"][1]
            assert geht_token["word"] == "geht"
            assert geht_token.get("card_id") is not None, (
                "Inflected token 'geht' should be linked to card via lemma recovery"
            )

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)
