"""Focused unit tests for story_dialog.py behavior contracts."""

from __future__ import annotations

import importlib
import sys
import types
from unittest.mock import MagicMock, patch


class _FakeDialog:
    def __init__(self, parent: object) -> None:
        self.parent = parent
        self.window_title = ""
        self.minimum_size: tuple[int, int] | None = None
        self.modal = True
        self.closed = False
        self.maximized = False
        self.raised = False
        self.activated = False
        self.base_close_event = None

    def setWindowTitle(self, title: str) -> None:
        self.window_title = title

    def setMinimumSize(self, width: int, height: int) -> None:
        self.minimum_size = (width, height)

    def setModal(self, value: bool) -> None:
        self.modal = value

    def close(self) -> None:
        self.closed = True

    def showMaximized(self) -> None:
        self.maximized = True

    def raise_(self) -> None:
        self.raised = True

    def activateWindow(self) -> None:
        self.activated = True

    def closeEvent(self, event: object) -> None:
        self.base_close_event = event


class _FakeLayout:
    def __init__(self, parent: object | None = None) -> None:
        self.parent = parent
        self.widgets: list[object] = []
        self.layouts: list[object] = []

    def addWidget(self, widget: object) -> None:
        self.widgets.append(widget)

    def addLayout(self, layout: object) -> None:
        self.layouts.append(layout)

    def addStretch(self) -> None:
        pass


class _FakeLabel:
    def __init__(self, text: str) -> None:
        self.text = text

    def setStyleSheet(self, style: str) -> None:
        self.style = style


class _FakeSignal:
    def __init__(self) -> None:
        self.callback = None


class _FakeButton:
    def __init__(self, text: str) -> None:
        self.text = text
        self.clicked = _FakeSignal()


def _fake_qconnect(signal: _FakeSignal, callback) -> None:
    signal.callback = callback


class _FakePage:
    def __init__(self) -> None:
        self.runJavaScript = MagicMock()


class _FakeWebView:
    def __init__(self, parent: object | None = None) -> None:
        self.parent = parent
        self.requiresCol = True
        self.eval = MagicMock()
        self.setHtml = MagicMock()
        self.bridge_command = None
        self._page = _FakePage()

    def set_bridge_command(self, callback, context: object) -> None:
        self.bridge_command = (callback, context)

    def page(self) -> _FakePage:
        return self._page


def _reload_story_dialog_module():
    import aqt.qt as aqt_qt
    import aqt.webview as aqt_webview

    original_qdialog = aqt_qt.QDialog
    original_qvbox = aqt_qt.QVBoxLayout
    original_qhbox = aqt_qt.QHBoxLayout
    original_qlabel = aqt_qt.QLabel
    original_qpush = aqt_qt.QPushButton
    original_qconnect = aqt_qt.qconnect
    original_webview = aqt_webview.AnkiWebView

    aqt_qt.QDialog = _FakeDialog
    aqt_qt.QVBoxLayout = _FakeLayout
    aqt_qt.QHBoxLayout = _FakeLayout
    aqt_qt.QLabel = _FakeLabel
    aqt_qt.QPushButton = _FakeButton
    aqt_qt.qconnect = _fake_qconnect
    aqt_webview.AnkiWebView = _FakeWebView

    sys.modules.pop("anki_short_story.story_dialog", None)
    import anki_short_story.story_dialog as module

    reloaded = importlib.reload(module)

    aqt_qt.QDialog = original_qdialog
    aqt_qt.QVBoxLayout = original_qvbox
    aqt_qt.QHBoxLayout = original_qhbox
    aqt_qt.QLabel = original_qlabel
    aqt_qt.QPushButton = original_qpush
    aqt_qt.qconnect = original_qconnect
    aqt_webview.AnkiWebView = original_webview

    return reloaded


class TestRenderStoryHtml:
    """Test HTML rendering behavior that is hard to see from pure service tests."""

    def test_falls_back_to_default_initial_state_and_escapes_script_tags(self):
        from anki_short_story.story_dialog import _render_story_html

        bundle_js = MagicMock()
        bundle_js.exists.return_value = True
        bundle_js.read_text.return_value = "console.log('bundle');"

        bundle_css = MagicMock()
        bundle_css.exists.return_value = True
        bundle_css.read_text.return_value = "body{color:black;}"

        fallback_state = {
            "cards": [{"word": "</script>"}],
            "tweaks": [],
            "config": {"annotated_mode": False},
            "hobo_mode": {"active": False},
            "fsrs_enabled": False,
            "unmapped_note_types": [],
            "is_dark_mode": True,
            "version": "test-version",
        }

        with (
            patch("anki_short_story.story_dialog._is_dark_theme", return_value=True),
            patch("anki_short_story.story_dialog._BUNDLE_JS", bundle_js),
            patch("anki_short_story.story_dialog._BUNDLE_CSS", bundle_css),
            patch("anki_short_story.card_strategies.is_fsrs_enabled", return_value=False),
            patch(
                "anki_short_story.story_initial_state.build_story_initial_state",
                side_effect=RuntimeError("boom"),
            ),
            patch(
                "anki_short_story.story_initial_state.default_initial_state",
                return_value=fallback_state,
            ),
        ):
            html = _render_story_html([], {}, 3, [])

        assert 'window.__INITIAL_STATE__ = {"cards": [{"word": "<\\/script>"}]' in html
        assert "<html lang=\"en\" class=\"dark\">" in html
        assert "console.log('bundle');" in html
        assert "body{color:black;}" in html

    def test_uses_palette_fallback_for_dark_mode_detection(self):
        from anki_short_story.story_dialog import _is_dark_theme

        palette = MagicMock()
        palette.color.return_value.lightness.return_value = 40
        sys.modules["aqt"].mw.app.palette.return_value = palette

        with patch.dict(sys.modules, {"aqt.theme": types.ModuleType("aqt.theme")}, clear=False):
            del sys.modules["aqt.theme"]
            assert _is_dark_theme() is True

    def test_renders_without_bundle_when_assets_are_missing(self):
        from anki_short_story.story_dialog import _render_story_html

        bundle_js = MagicMock()
        bundle_js.exists.return_value = False

        bundle_css = MagicMock()
        bundle_css.exists.return_value = False

        with (
            patch("anki_short_story.story_dialog._BUNDLE_JS", bundle_js),
            patch("anki_short_story.story_dialog._BUNDLE_CSS", bundle_css),
            patch("anki_short_story.story_dialog._is_dark_theme", return_value=False),
            patch("anki_short_story.card_strategies.is_fsrs_enabled", return_value=False),
            patch(
                "anki_short_story.story_initial_state.build_story_initial_state",
                return_value='{"cards":[],"tweaks":[],"config":{},"hobo_mode":{"active":false},"fsrs_enabled":false,"unmapped_note_types":[],"is_dark_mode":false,"version":"x"}',
            ),
        ):
            html = _render_story_html([], {}, 1, [])

        assert "<style></style>" in html
        assert "<script></script>" in html


class TestStoryWebDialogClass:
    def test_open_if_cards_replaces_existing_singleton(self):
        module = _reload_story_dialog_module()
        existing = MagicMock()
        cards = [{"card_id": 1}]

        with (
            patch("anki_short_story.db_helpers.get_deck_name", return_value="Deck"),
            patch.object(module.StoryWebDialog, "_load_ui", autospec=True),
            patch(
                "anki_short_story.story_service.get_cards_for_story_with_strategy",
                return_value=(cards, ["Basic"]),
            ),
        ):
            module.StoryWebDialog._instance = existing
            opened = module.StoryWebDialog.open_if_cards(object(), 42)

        assert opened is True
        existing.close.assert_called_once_with()
        current = module.StoryWebDialog.current()
        assert current is not None
        assert current.deck_id == 42
        assert current.cards == cards
        assert current.unmapped_note_types == ["Basic"]
        assert current.maximized is True
        assert current.raised is True
        assert current.activated is True

    def test_load_ui_refetches_cards_and_sets_html(self):
        module = _reload_story_dialog_module()

        with (
            patch("anki_short_story.db_helpers.get_deck_name", return_value="Deck"),
            patch.object(module.StoryWebDialog, "_load_ui", lambda self: None),
        ):
            dialog = module.StoryWebDialog(object(), 7, [{"card_id": 1}], [])

        sys.modules["aqt"].mw.addonManager.getConfig.return_value = {
            "card_selection": {
                "strategy": "forgotten",
                "days_back": 3,
                "suspended": "only",
            },
        }
        fresh_cards = [{"card_id": 9, "word": "Wolke"}]

        with (
            patch(
                "anki_short_story.story_service.get_cards_for_story_with_strategy",
                return_value=(fresh_cards, ["Cloze"]),
            ) as mock_get_cards,
            patch(
                "anki_short_story.story_dialog._render_story_html",
                return_value="<html>fresh</html>",
            ) as mock_render,
        ):
            module.StoryWebDialog._load_ui(dialog)

        assert dialog.cards == fresh_cards
        assert dialog.unmapped_note_types == ["Cloze"]
        dialog.webview.setHtml.assert_called_once_with("<html>fresh</html>")
        mock_get_cards.assert_called_once()
        assert mock_get_cards.call_args.kwargs["strategy"] == "forgotten"
        assert mock_get_cards.call_args.kwargs["days_back"] == 3
        assert mock_get_cards.call_args.kwargs["suspended"] == "only"
        mock_render.assert_called_once()

    def test_bridge_command_forwards_with_refresh_callback(self):
        module = _reload_story_dialog_module()

        with (
            patch("anki_short_story.db_helpers.get_deck_name", return_value="Deck"),
            patch.object(module.StoryWebDialog, "_load_ui", lambda self: None),
        ):
            dialog = module.StoryWebDialog(object(), 7, [], [])

        dialog._load_ui = MagicMock()

        with patch(
            "anki_short_story.story_dialog_commands.handle_story_command",
        ) as mock_handle:
            dialog.dispatch_bridge_command("open_settings")

        mock_handle.assert_called_once()
        assert mock_handle.call_args.args[0] == "open_settings"
        assert mock_handle.call_args.args[1] is dialog.webview.eval
        assert mock_handle.call_args.kwargs["deck_id"] == 7
        on_settings_closed = mock_handle.call_args.kwargs["on_settings_closed"]
        on_settings_closed()
        dialog._load_ui.assert_called_once_with()

    def test_close_event_cleans_up_tts_files_and_clears_singleton(self):
        module = _reload_story_dialog_module()

        with (
            patch("anki_short_story.db_helpers.get_deck_name", return_value="Deck"),
            patch.object(module.StoryWebDialog, "_load_ui", lambda self: None),
        ):
            dialog = module.StoryWebDialog(object(), 7, [], [])

        module.StoryWebDialog._instance = dialog

        with patch("anki_short_story.tts.cleanup_tts_files") as mock_cleanup:
            dialog.closeEvent("evt")

        mock_cleanup.assert_called_once_with(
            "/tmp/anki-short-story-profile/temp/anki_short_story",
        )
        assert module.StoryWebDialog.current() is None
        assert dialog.base_close_event == "evt"

    def test_run_js_supports_eval_and_callback_paths(self):
        module = _reload_story_dialog_module()

        with (
            patch("anki_short_story.db_helpers.get_deck_name", return_value="Deck"),
            patch.object(module.StoryWebDialog, "_load_ui", lambda self: None),
        ):
            dialog = module.StoryWebDialog(object(), 7, [], [])

        callback = MagicMock()
        dialog.run_js("window.test = 1;")
        dialog.run_js("window.test = 2;", callback)

        dialog.webview.eval.assert_called_once_with("window.test = 1;")
        dialog.webview.page().runJavaScript.assert_called_once_with(
            "window.test = 2;",
            callback,
        )
