"""E2E tests for annotated mode — Stage 1 acceptance criteria.

Maps to: E2E-6, E2E-7, E2E-10, E2E-16 from STRUCTURED_OUTPUT_REQUIREMENTS.md.

Uses real Anki runtime, real Qt widgets, and the local LLM test server.
All tests are expected to FAIL until Stage 1 implementation lands.

Run with Anki's uv:
    /Applications/Anki.app/Contents/MacOS/uv run pytest e2e/test_annotated_mode.py -v
"""

from __future__ import annotations

import json
import time
import uuid

import pytest
from PyQt6.QtWidgets import QApplication

from e2e.fixtures.annotated_story import (
    make_annotated_fixture_json,
    make_degraded_fixture_json,
)

ADDON_NUMERIC_ID = "1000000001"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _capture_story_eval(dialog) -> list[str]:
    """Replace dialog.webview.eval with a capturing stub; return the log."""
    calls: list[str] = []
    dialog.webview.eval = lambda js: calls.append(js)
    return calls


def _open_story_dialog(anki_mw, collection_with_cards, qtbot):
    """Open StoryWebDialog for the test collection's deck."""
    from anki_short_story.story_dialog import StoryWebDialog

    StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
    dialog = StoryWebDialog._instance
    assert dialog is not None, "StoryWebDialog did not open"
    qtbot.addWidget(dialog)
    return dialog


def _async_cmd(op: str, payload: dict) -> str:
    """Build an async_cmd pycmd string."""
    return "async_cmd:" + json.dumps(
        {"id": str(uuid.uuid4()), "op": op, "payload": payload}
    )


def _extract_async_done_result(calls: list[str]) -> dict | None:
    """Find the first onAsyncDone call and parse its result."""
    for c in calls:
        if "onAsyncDone" not in c:
            continue
        start = c.index("(") + 1
        end = c.rindex(")")
        payload = json.loads(c[start:end])
        return payload
    return None


def _enable_annotated_mode(anki_mw) -> None:
    """Enable annotated mode in the addon config."""
    cfg = anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or {}
    cfg["annotated_mode"] = True
    cfg["target_language"] = "German"
    cfg["translation_language"] = "English"
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, cfg)


def _disable_annotated_mode(anki_mw) -> None:
    """Disable annotated mode in the addon config."""
    cfg = anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or {}
    cfg["annotated_mode"] = False
    cfg.pop("target_language", None)
    cfg.pop("translation_language", None)
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, cfg)


def _wait_for_svelte_mount(dialog, timeout_s: float = 5.0) -> None:
    """Poll until the Svelte story app has mounted (Generate Story button exists)."""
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
    """Trigger story generation by calling pycmd() directly in the webview JS context.

    Uses page().runJavaScript() which bypasses AnkiWebView's _domDone queue,
    ensuring execution even if the queue hasn't drained yet. The result flows
    back via eval_fn → window.onAsyncDone → Svelte re-render.

    IMPORTANT: The eval_fn callback from _handle_async_cmd uses
    dialog.webview.eval() which is queued behind _domDone. To ensure
    the callback reaches the webview, we also patch eval to use
    runJavaScript directly.
    """
    # Patch eval to bypass the _domDone queue for this dialog
    page = dialog.webview.page()
    original_eval = dialog.webview.eval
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


# ===========================================================================
# E2E-6 — Annotated generation succeeds end-to-end
# ===========================================================================


class TestAnnotatedGeneration:
    """E2E-6: Annotated generation with local test server returns story_data."""

    def test_annotated_generate_returns_story_data(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Annotated generate_story succeeds and result contains story_data."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        card_ids = collection_with_cards["card_ids"][:3]
        dialog._on_bridge_cmd(_async_cmd("generate_story", {"card_ids": card_ids}))

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in calls),
            timeout=10000,
        )

        payload = _extract_async_done_result(calls)
        assert payload is not None
        assert payload["ok"] is True, f"Expected ok:true, got: {payload}"

        result = payload["result"]
        # Annotated mode should return story_data with paragraphs
        assert "story_data" in result, (
            f"Expected story_data in result keys: {list(result.keys())}"
        )
        assert "paragraphs" in result["story_data"]

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_annotated_generate_conversation_uses_plain_text(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Annotated mode: conversation history uses plain text, not JSON."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        card_ids = collection_with_cards["card_ids"][:3]
        dialog._on_bridge_cmd(_async_cmd("generate_story", {"card_ids": card_ids}))

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in calls),
            timeout=10000,
        )

        payload = _extract_async_done_result(calls)
        assert payload is not None and payload["ok"] is True

        conversation = payload["result"]["conversation"]
        assistant_content = conversation[1]["content"]
        # Should be plain text, not JSON
        assert "{" not in assistant_content, (
            f"Conversation should be plain text, got JSON: {assistant_content[:100]}"
        )
        # Should contain actual story text
        assert "steht" in assistant_content or "Tag" in assistant_content

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)


# ===========================================================================
# E2E-7 — Structured rendering (no raw HTML)
# ===========================================================================


class TestAnnotatedRendering:
    """E2E-7: Annotated story renders tokens, not raw HTML."""

    def test_annotated_story_renders_tokens_not_html(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """After annotated generation, DOM has token spans, not raw HTML."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)

        card_ids = collection_with_cards["card_ids"][:3]
        _trigger_generate_via_pycmd(dialog, card_ids)

        # Wait for annotated tokens to appear in DOM
        assert _poll_for_element(
            dialog,
            "document.querySelectorAll('[data-pos]').length > 0",
        ), "Expected [data-pos] token elements in DOM"

        # Verify paragraph structure
        assert _poll_for_element(
            dialog,
            "document.querySelectorAll('[data-paragraph]').length > 0",
        ), "Expected [data-paragraph] elements in DOM"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_plain_mode_still_renders_html(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Plain mode: story rendered via existing HTML path."""
        _disable_annotated_mode(anki_mw)
        local_llm_config.set_response("<p>Es war einmal ein Test.</p>")

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        calls = _capture_story_eval(dialog)

        card_ids = collection_with_cards["card_ids"][:3]
        dialog._on_bridge_cmd(_async_cmd("generate_story", {"card_ids": card_ids}))

        qtbot.waitUntil(
            lambda: any("onAsyncDone" in c for c in calls),
            timeout=10000,
        )

        payload = _extract_async_done_result(calls)
        assert payload is not None and payload["ok"] is True

        result = payload["result"]
        # Plain mode should return story (HTML string), not story_data
        assert "story" in result
        assert "story_data" not in result

        dialog.close()
        QApplication.processEvents()


# ===========================================================================
# E2E-10 — Sentence translation control
# ===========================================================================


class TestSentenceTranslation:
    """E2E-10: Sentence translation icon opens popover with translation text."""

    def test_sentence_translation_icon_exists(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """After annotated generation, each sentence has a translation icon."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        card_ids = collection_with_cards["card_ids"][:3]
        _trigger_generate_via_pycmd(dialog, card_ids)

        assert _poll_for_element(
            dialog,
            "document.querySelectorAll('[data-sentence-translate]').length >= 3",
        ), "Expected >= 3 sentence translation icons"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_sentence_translation_opens_popover(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Clicking the translation icon shows a popover with translation text."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        card_ids = collection_with_cards["card_ids"][:3]
        _trigger_generate_via_pycmd(dialog, card_ids)

        assert _poll_for_element(
            dialog,
            "document.querySelectorAll('[data-sentence-translate]').length > 0",
        ), "Sentence translate icons not found"

        dialog.webview.page().runJavaScript(
            "document.querySelector('[data-sentence-translate]').click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        assert _poll_for_element(
            dialog,
            """(() => {
                const pop = document.querySelector('[data-sentence-translation-popover]');
                return pop !== null && pop.textContent.includes('He gets up');
            })()""",
            timeout_s=5.0,
        ), "Translation popover not visible"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_sentence_translation_closes(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """After opening, clicking outside closes the translation popover."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_annotated_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        card_ids = collection_with_cards["card_ids"][:3]
        _trigger_generate_via_pycmd(dialog, card_ids)

        assert _poll_for_element(
            dialog,
            "document.querySelectorAll('[data-sentence-translate]').length > 0",
        )

        dialog.webview.page().runJavaScript(
            "document.querySelector('[data-sentence-translate]').click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        dialog.webview.page().runJavaScript("document.body.click()")
        QApplication.processEvents()
        time.sleep(0.3)

        assert _poll_for_element(
            dialog,
            "document.querySelector('[data-sentence-translation-popover]') === null",
            timeout_s=5.0,
        ), "Translation popover should close"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)


# ===========================================================================
# E2E-16 — Per-sentence degraded rendering
# ===========================================================================


class TestDegradedSentence:
    """E2E-16: Sentence with reconstruction mismatch degrades gracefully."""

    def test_degraded_sentence_renders_plain_text(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Mismatched sentence renders as plain original text, neighbors stay interactive."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_degraded_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        card_ids = collection_with_cards["card_ids"][:3]
        _trigger_generate_via_pycmd(dialog, card_ids)

        assert _poll_for_element(
            dialog,
            "document.querySelectorAll('[data-pos]').length > 0",
        ), "Expected interactive tokens"

        assert _poll_for_element(
            dialog,
            """(() => {
                const degraded = document.querySelector('[data-degraded]');
                return degraded !== null && degraded.textContent.includes('Die Sonne scheint.');
            })()""",
        ), "Degraded sentence should contain 'Die Sonne scheint.' as plain text"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_degraded_sentence_has_visual_indicator(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Degraded sentence has a visual indicator (data-degraded attribute)."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_degraded_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        card_ids = collection_with_cards["card_ids"][:3]
        _trigger_generate_via_pycmd(dialog, card_ids)

        assert _poll_for_element(
            dialog,
            "document.querySelectorAll('[data-degraded]').length > 0",
        ), "Expected [data-degraded] element"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)

    def test_degraded_sentence_translation_still_works(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Degraded sentence still has a working translation icon."""
        _enable_annotated_mode(anki_mw)
        local_llm_config.set_response(make_degraded_fixture_json())

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)
        _wait_for_svelte_mount(dialog)
        card_ids = collection_with_cards["card_ids"][:3]
        _trigger_generate_via_pycmd(dialog, card_ids)

        assert _poll_for_element(
            dialog,
            "document.querySelectorAll('[data-degraded]').length > 0",
        )

        assert _poll_for_element(
            dialog,
            """(() => {
                const degraded = document.querySelector('[data-degraded]');
                if (!degraded) return false;
                const parent = degraded.closest('[data-sentence]') || degraded.parentElement;
                return parent && parent.querySelector('[data-sentence-translate]') !== null;
            })()""",
        ), "Degraded sentence should have translation icon"

        dialog.close()
        QApplication.processEvents()
        _disable_annotated_mode(anki_mw)
