"""E2E tests for annotated mode settings — Stage 2 acceptance criteria.

Maps to: E2E-1, E2E-2, E2E-3, E2E-4, E2E-5, E2E-18, E2E-22.

Uses real Anki runtime, real Qt widgets, and the local LLM test server.
All tests are expected to FAIL until Stage 2 implementation lands.

Run with Anki's uv:
    /Applications/Anki.app/Contents/MacOS/uv run pytest e2e/test_annotated_settings.py -v
"""

from __future__ import annotations

import json
import time
import uuid

import pytest
from PyQt6.QtWidgets import QApplication

from e2e.fixtures.annotated_story import make_annotated_fixture_json

ADDON_NUMERIC_ID = "1000000001"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _wait_for_tabs(dialog, n_expected: int = 7, timeout_s: float = 5.0) -> None:
    """Poll until n_expected .tab-btn elements appear in the webview DOM."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        result: list = []
        dialog._webview.page().runJavaScript(
            "document.querySelectorAll('.tab-btn').length",
            lambda n, _r=result: _r.append(n),
        )
        for _ in range(20):
            QApplication.processEvents()
            time.sleep(0.01)
        if result and result[0] >= n_expected:
            return
        time.sleep(0.05)
    raise TimeoutError(
        f"Expected {n_expected} tabs, got {result[0] if result else 'none'}"
    )


def _click_tab_by_label(dialog, label: str) -> None:
    """Click a tab button by its label text."""
    dialog._webview.eval(
        f"""
        Array.from(document.querySelectorAll('.tab-btn'))
            .find(b => b.textContent.trim() === '{label}')
            ?.click()
        """
    )
    QApplication.processEvents()
    time.sleep(0.1)


def _open_settings_dialog(anki_mw, qtbot):
    """Open the real SettingsDialog and return it."""
    from anki_short_story.settings import SettingsDialog

    dialog = SettingsDialog(anki_mw)
    qtbot.addWidget(dialog)
    dialog.show()
    QApplication.processEvents()
    return dialog


def _set_config(anki_mw, overrides: dict) -> None:
    """Update addon config with overrides."""
    cfg = anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or {}
    cfg.update(overrides)
    anki_mw.addonManager.writeConfig(ADDON_NUMERIC_ID, cfg)


def _get_config(anki_mw) -> dict:
    """Read current addon config."""
    return anki_mw.addonManager.getConfig(ADDON_NUMERIC_ID) or {}


def _open_story_dialog(anki_mw, collection_with_cards, qtbot):
    """Open StoryWebDialog for the test collection's deck."""
    from anki_short_story.story_dialog import StoryWebDialog

    StoryWebDialog.open_if_cards(anki_mw, collection_with_cards["deck_id"])
    dialog = StoryWebDialog._instance
    assert dialog is not None, "StoryWebDialog did not open"
    qtbot.addWidget(dialog)
    return dialog


def _capture_story_eval(dialog) -> list[str]:
    """Replace dialog.webview.eval with a capturing stub."""
    calls: list[str] = []
    dialog.webview.eval = lambda js: calls.append(js)
    return calls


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
        return json.loads(c[start:end])
    return None


def _js_query_bool(dialog, js_expr: str, timeout_ms: int = 3000) -> bool:
    """Run a JS expression and return its boolean result."""
    result = [None]

    def _cb(val):
        result[0] = val

    dialog._webview.page().runJavaScript(js_expr, _cb)
    deadline = time.time() + timeout_ms / 1000
    while result[0] is None and time.time() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)
    return bool(result[0])


def _js_query_text(dialog, js_expr: str, timeout_ms: int = 3000) -> str:
    """Run a JS expression and return its string result."""
    result = [None]

    def _cb(val):
        result[0] = val

    dialog._webview.page().runJavaScript(js_expr, _cb)
    deadline = time.time() + timeout_ms / 1000
    while result[0] is None and time.time() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)
    return str(result[0]) if result[0] is not None else ""


# ===========================================================================
# E2E-1 — Annotated settings tab is reachable
# ===========================================================================


class TestAnnotatedSettingsTab:
    """E2E-1: Annotated settings tab exists and is navigable."""

    def test_annotated_tab_exists_in_settings(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """Settings dialog has 7 tabs, including one for annotated mode."""
        dialog = _open_settings_dialog(anki_mw, qtbot)
        _wait_for_tabs(dialog, n_expected=7)

        # Click the annotated tab
        _click_tab_by_label(dialog, "Annotated mode")

        # Verify it became active
        active = _js_query_text(
            dialog,
            "document.querySelector('.tab-btn.active')?.textContent?.trim() ?? ''",
        )
        assert "Annotated" in active, f"Expected 'Annotated' tab active, got: {active}"

        dialog.close()
        QApplication.processEvents()


# ===========================================================================
# E2E-2 — Enable, save, and reload annotated mode
# ===========================================================================


class TestAnnotatedModeSaveRoundtrip:
    """E2E-2: Annotated mode can be enabled, saved, and reloaded."""

    def test_annotated_mode_save_roundtrip(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Enable annotated mode in Settings, click OK, verify config persisted."""
        # Ensure local provider (supports structured output)
        _set_config(anki_mw, {"llm": {**_get_config(anki_mw).get("llm", {}), "provider": "local"}})

        dialog = _open_settings_dialog(anki_mw, qtbot)
        _wait_for_tabs(dialog, n_expected=7)

        # Navigate to annotated tab and enable
        _click_tab_by_label(dialog, "Annotated mode")
        time.sleep(0.2)

        # Enable annotated mode toggle
        dialog._webview.eval(
            """
            const cb = document.querySelector('[data-annotated-toggle]');
            if (cb && !cb.checked) cb.click();
            """
        )
        QApplication.processEvents()
        time.sleep(0.1)

        # Set target_language
        dialog._webview.eval(
            """
            const tl = document.querySelector('[data-target-language]');
            if (tl) { tl.value = 'German'; tl.dispatchEvent(new Event('input')); }
            """
        )
        QApplication.processEvents()

        # Set translation_language
        dialog._webview.eval(
            """
            const tr = document.querySelector('[data-translation-language]');
            if (tr) { tr.value = 'English'; tr.dispatchEvent(new Event('input')); }
            """
        )
        QApplication.processEvents()

        # Click OK
        dialog._webview.eval(
            "document.querySelector('.btn-primary')?.click()"
        )
        QApplication.processEvents()
        time.sleep(0.3)

        # Verify config was persisted
        cfg = _get_config(anki_mw)
        assert cfg.get("annotated_mode") is True
        assert cfg.get("target_language") == "German"
        assert cfg.get("translation_language") == "English"


# ===========================================================================
# E2E-3 — Unsupported provider disables annotated mode
# ===========================================================================


class TestProviderGating:
    """E2E-3: Unsupported providers disable annotated mode in settings."""

    def test_unsupported_provider_disables_annotated(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """With anthropic provider, annotated toggle is disabled with notification."""
        _set_config(anki_mw, {
            "llm": {**_get_config(anki_mw).get("llm", {}), "provider": "anthropic"},
        })

        dialog = _open_settings_dialog(anki_mw, qtbot)
        _wait_for_tabs(dialog, n_expected=7)
        _click_tab_by_label(dialog, "Annotated mode")
        time.sleep(0.3)

        # Checkbox should be disabled
        is_disabled = _js_query_bool(
            dialog,
            "document.querySelector('[data-annotated-toggle]')?.disabled === true",
        )
        assert is_disabled, "Annotated toggle should be disabled for anthropic"

        # Notification message should be visible
        has_notification = _js_query_bool(
            dialog,
            """
            document.querySelector('[data-provider-notification]')
                ?.textContent?.includes('structured-output') ?? false
            """,
        )
        assert has_notification, "Should show structured-output notification"

        dialog.close()
        QApplication.processEvents()

    def test_switching_to_supported_provider_re_enables(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """After switching from anthropic to openai, annotated toggle is re-enabled."""
        _set_config(anki_mw, {
            "llm": {**_get_config(anki_mw).get("llm", {}), "provider": "anthropic"},
        })

        dialog = _open_settings_dialog(anki_mw, qtbot)
        _wait_for_tabs(dialog, n_expected=7)

        # Switch provider to openai in AI tab
        _click_tab_by_label(dialog, "AI services")
        time.sleep(0.2)
        dialog._webview.eval(
            """
            const sel = document.querySelector('[data-provider-select]') ||
                        document.querySelector('select');
            if (sel) { sel.value = 'openai'; sel.dispatchEvent(new Event('change')); }
            """
        )
        QApplication.processEvents()
        time.sleep(0.2)

        # Navigate to annotated tab
        _click_tab_by_label(dialog, "Annotated mode")
        time.sleep(0.3)

        # Checkbox should be enabled but unchecked
        is_enabled = _js_query_bool(
            dialog,
            "document.querySelector('[data-annotated-toggle]')?.disabled === false",
        )
        assert is_enabled, "Annotated toggle should be enabled for openai"

        is_unchecked = _js_query_bool(
            dialog,
            "document.querySelector('[data-annotated-toggle]')?.checked === false",
        )
        assert is_unchecked, "Annotated toggle should be unchecked after re-enable"

        dialog.close()
        QApplication.processEvents()


# ===========================================================================
# E2E-4, E2E-5 — Missing language fields block generation
# ===========================================================================


class TestLanguageValidation:
    """E2E-4/5: Missing target or translation language blocks annotated generation."""

    def test_missing_target_language_blocks_generation(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Annotated mode with empty target_language fails with error."""
        _set_config(anki_mw, {
            "annotated_mode": True,
            "target_language": "",
            "translation_language": "English",
        })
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
        assert payload["ok"] is False, f"Expected generation to fail, got: {payload}"
        assert "target_language" in payload.get("error", "").lower()

        dialog.close()
        QApplication.processEvents()
        _set_config(anki_mw, {"annotated_mode": False})

    def test_missing_translation_language_blocks_generation(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """Annotated mode with empty translation_language fails with error."""
        _set_config(anki_mw, {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "",
        })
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
        assert payload["ok"] is False
        assert "translation_language" in payload.get("error", "").lower()

        dialog.close()
        QApplication.processEvents()
        _set_config(anki_mw, {"annotated_mode": False})


# ===========================================================================
# E2E-18 — Story rerenders after settings change
# ===========================================================================


class TestSettingsRerender:
    """E2E-18: Story window rerenders after annotated settings change."""

    def test_story_rerenders_after_annotated_settings_change(
        self, anki_mw, collection_with_cards, qtbot
    ) -> None:
        """Open story, change annotated settings, verify story reloads."""
        from unittest.mock import patch as mock_patch

        dialog = _open_story_dialog(anki_mw, collection_with_cards, qtbot)

        # Capture setHtml calls to detect reload
        reload_calls: list[str] = []
        original_set_html = dialog.webview.setHtml

        def _capture_html(html, *args, **kwargs):
            reload_calls.append(html)
            original_set_html(html, *args, **kwargs)

        dialog.webview.setHtml = _capture_html

        # Enable annotated mode in config
        _set_config(anki_mw, {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
        })

        # Simulate settings close callback (this is what happens after OK)
        dialog._load_ui()
        QApplication.processEvents()
        time.sleep(0.5)

        # Verify reload happened and new state has annotated_mode
        assert len(reload_calls) > 0, "Story dialog should have reloaded"

        # Extract initial state from the last HTML reload
        last_html = reload_calls[-1]
        assert "window.__INITIAL_STATE__" in last_html

        # Parse the initial state JSON
        start = last_html.index("window.__INITIAL_STATE__") + len("window.__INITIAL_STATE__ = ")
        end = last_html.index(";</script>", start)
        state = json.loads(last_html[start:end])
        assert state["config"].get("annotated_mode") is True

        dialog.close()
        QApplication.processEvents()
        _set_config(anki_mw, {"annotated_mode": False})


# ===========================================================================
# E2E-22 — Annotated prompt uses target_language
# ===========================================================================


class TestAnnotatedPromptLanguage:
    """E2E-22: Annotated generation uses target_language, not Language variable."""

    def test_annotated_generation_uses_target_language(
        self, anki_mw, collection_with_cards, local_llm_config, qtbot
    ) -> None:
        """With target_language set and no Language prompt variable, generation succeeds."""
        cfg = _get_config(anki_mw)
        # Remove Language from prompt_variables if present
        variables = [v for v in cfg.get("prompt_variables", []) if v.get("name") != "Language"]
        _set_config(anki_mw, {
            "annotated_mode": True,
            "target_language": "German",
            "translation_language": "English",
            "prompt_variables": variables,
        })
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
        assert payload["ok"] is True, (
            f"Expected ok:true (target_language should work without Language variable), "
            f"got error: {payload.get('error')}"
        )

        dialog.close()
        QApplication.processEvents()
        _set_config(anki_mw, {"annotated_mode": False})
