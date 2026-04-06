"""E2E tests for annotated mode settings — Stage 2 acceptance criteria.

Maps to: E2E-1, E2E-2, E2E-3, E2E-4, E2E-5, E2E-18, E2E-22.

Uses real Anki runtime, real Qt widgets, and the local LLM test server.
All tests are expected to FAIL until Stage 2 implementation lands.

Run with Anki's uv:
    /Applications/Anki.app/Contents/MacOS/uv run pytest e2e/test_annotated_settings.py -v
"""

from __future__ import annotations

import json
import uuid

from PyQt6.QtWidgets import QApplication

from e2e.fixtures.annotated_story import make_annotated_fixture_json
from e2e.helpers import parse_async_done_payload, wait_for_js_condition

ADDON_NUMERIC_ID = "1000000001"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _wait_for_tabs(dialog, n_expected: int = 7, timeout_s: float = 2.0) -> None:
    """Wait until the settings tabs are mounted."""
    try:
        wait_for_js_condition(
            dialog,
            "document.querySelectorAll('[role=\"tab\"]').length",
            predicate=lambda n: n >= n_expected,
            timeout=timeout_s,
        )
    except TimeoutError as exc:
        raise TimeoutError(f"Expected {n_expected} tabs, got fewer") from exc


def _click_tab_by_label(dialog, label: str) -> None:
    """Click a tab button by its label text."""
    dialog.run_js(
        f"""
        Array.from(document.querySelectorAll('[role="tab"]'))
            .find(b => b.textContent.trim() === '{label}')
            ?.click()
        """
    )
    QApplication.processEvents()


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
    dialog = StoryWebDialog.current()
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
    return parse_async_done_payload(calls)


def _js_query_bool(dialog, js_expr: str, timeout_ms: int = 2000) -> bool:
    """Run a JS expression and return True if it becomes truthy."""
    try:
        wait_for_js_condition(dialog, js_expr, timeout=timeout_ms / 1000)
        return True
    except TimeoutError:
        return False


def _js_query_text(dialog, js_expr: str, timeout_ms: int = 2000) -> str:
    """Run a JS expression and return its string result (waits for non-empty)."""
    try:
        value = wait_for_js_condition(
            dialog, js_expr, predicate=lambda s: bool(s), timeout=timeout_ms / 1000
        )
        return str(value)
    except TimeoutError:
        return ""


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

        # Verify it became active — wait for the specific label, not just any
        # selected tab (default "AI services" is already selected before click).
        try:
            active = wait_for_js_condition(
                dialog,
                "document.querySelector('[role=\"tab\"][aria-selected=\"true\"]')?.textContent?.trim() ?? ''",
                predicate=lambda s: "Annotated" in str(s),
                timeout=2.0,
            )
        except TimeoutError:
            active = ""
        assert "Annotated" in active, f"Expected 'Annotated' tab active, got: {active!r}"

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

        # Enable annotated mode toggle
        dialog.run_js(
            """
            const cb = document.querySelector('[data-annotated-toggle]');
            if (cb && !cb.checked) cb.click();
            """
        )

        # Set target_language in Prompt tab (bubbles=true so Svelte 5 delegated listener fires)
        _click_tab_by_label(dialog, "Prompt")
        dialog.run_js(
            """
            const tl = document.querySelector('[data-target-language]');
            if (tl) { tl.value = 'German'; tl.dispatchEvent(new Event('input', {bubbles: true})); }
            """
        )

        # Set translation_language
        dialog.run_js(
            """
            const tr = document.querySelector('[data-translation-language]');
            if (tr) { tr.value = 'English'; tr.dispatchEvent(new Event('input', {bubbles: true})); }
            """
        )

        # Click OK
        dialog.run_js(
            "Array.from(document.querySelectorAll('button')).find((btn) => btn.textContent?.trim() === 'OK')?.click()"
        )

        # Verify config was persisted
        qtbot.waitUntil(lambda: _get_config(anki_mw).get("annotated_mode") is True, timeout=3000)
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

        # Switch provider to openai in AI tab (bubbles=true for Svelte 5 delegated listeners)
        _click_tab_by_label(dialog, "AI services")
        dialog.run_js(
            """
            const sel = document.querySelector('[data-provider-select]') ||
                        document.querySelector('select');
            if (sel) { sel.value = 'openai'; sel.dispatchEvent(new Event('change', {bubbles: true})); }
            """
        )

        # Navigate to annotated tab
        _click_tab_by_label(dialog, "Annotated mode")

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
        dialog.dispatch_bridge_command(_async_cmd("generate_story", {"card_ids": card_ids}))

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
        dialog.dispatch_bridge_command(_async_cmd("generate_story", {"card_ids": card_ids}))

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
        dialog.dispatch_bridge_command(_async_cmd("generate_story", {"card_ids": card_ids}))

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
