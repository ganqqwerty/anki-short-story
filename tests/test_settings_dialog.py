from __future__ import annotations

import importlib
import sys
from unittest.mock import MagicMock, patch


class _FakeDialog:
    def __init__(self, parent: object) -> None:
        self.parent = parent
        self.window_title = ""
        self.minimum_width = None
        self.minimum_height = None

    def setWindowTitle(self, title: str) -> None:
        self.window_title = title

    def setMinimumWidth(self, width: int) -> None:
        self.minimum_width = width

    def setMinimumHeight(self, height: int) -> None:
        self.minimum_height = height


class _FakeLayout:
    def __init__(self, parent: object | None = None) -> None:
        self.parent = parent
        self.widgets: list[object] = []
        self.contents_margins = None

    def addWidget(self, widget: object) -> None:
        self.widgets.append(widget)

    def setContentsMargins(self, *margins: int) -> None:
        self.contents_margins = margins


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


def _reload_settings_module():
    import aqt.qt as aqt_qt
    import aqt.webview as aqt_webview

    original_qdialog = aqt_qt.QDialog
    original_qvbox = aqt_qt.QVBoxLayout
    original_webview = aqt_webview.AnkiWebView

    aqt_qt.QDialog = _FakeDialog
    aqt_qt.QVBoxLayout = _FakeLayout
    aqt_webview.AnkiWebView = _FakeWebView

    sys.modules.pop("anki_short_story.settings", None)
    import anki_short_story.settings as module

    reloaded = importlib.reload(module)

    aqt_qt.QDialog = original_qdialog
    aqt_qt.QVBoxLayout = original_qvbox
    aqt_webview.AnkiWebView = original_webview

    return reloaded


def test_render_settings_html_falls_back_and_escapes_script_tags():
    module = _reload_settings_module()

    bundle_js = MagicMock()
    bundle_js.exists.return_value = True
    bundle_js.read_text.return_value = "console.log('settings');"

    bundle_css = MagicMock()
    bundle_css.exists.return_value = True
    bundle_css.read_text.return_value = "body{background:black;}"

    with (
        patch.object(module, "_BUNDLE_JS", bundle_js),
        patch.object(module, "_BUNDLE_CSS", bundle_css),
        patch.object(module, "build_initial_state", side_effect=RuntimeError("boom")),
    ):
        html = module._render_settings_html({"token": "</script>"})

    assert '"token": "<\\/script>"' in html
    assert "console.log('settings');" in html
    assert "body{background:black;}" in html


def test_settings_dialog_allows_no_collection_and_wires_bridge():
    module = _reload_settings_module()

    with (
        patch.object(module, "build_initial_state", return_value='{"config":{}}'),
        patch.object(module, "handle_settings_command", return_value=True) as mock_handle,
    ):
        dialog = module.SettingsDialog(object())
        bridge_command, bridge_context = dialog._webview.bridge_command
        assert bridge_context is dialog
        bridge_command("settings_cancel")

    assert dialog._webview.requiresCol is False
    mock_handle.assert_called_once()
    assert mock_handle.call_args.args[0] == "settings_cancel"
    assert mock_handle.call_args.args[2] is dialog


def test_settings_dialog_run_js_supports_eval_and_callback_paths():
    module = _reload_settings_module()

    with patch.object(module, "build_initial_state", return_value='{"config":{}}'):
        dialog = module.SettingsDialog(object())

    callback = MagicMock()
    dialog.run_js("window.test = 1;")
    dialog.run_js("window.test = 2;", callback)

    dialog._webview.eval.assert_called_once_with("window.test = 1;")
    dialog._webview.page().runJavaScript.assert_called_once_with(
        "window.test = 2;",
        callback,
    )
