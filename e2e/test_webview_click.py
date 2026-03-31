"""Minimal test to verify programmatic button clicks work in AnkiWebView.

This test creates a simple HTML page with a button, clicks it via JS,
and verifies the click handler fired. Used to debug the DOM interaction
approach for annotated mode e2e tests.
"""

from __future__ import annotations

import time

from PyQt6.QtWidgets import QApplication


class TestWebviewClick:
    """Verify different methods of clicking a button in AnkiWebView."""

    def test_click_via_page_runjavascript(self, anki_mw, qtbot) -> None:
        """Click a button using page().runJavaScript('btn.click()')."""
        from aqt.webview import AnkiWebView

        wv = AnkiWebView(parent=anki_mw)
        qtbot.addWidget(wv)

        html = """
        <html><body>
        <div id="result">not clicked</div>
        <button id="btn" onclick="document.getElementById('result').textContent = 'clicked'">
            Click Me
        </button>
        </body></html>
        """
        wv.setHtml(html)
        wv.show()

        # Wait for page to load
        deadline = time.time() + 5.0
        while time.time() < deadline:
            result = []
            wv.page().runJavaScript(
                "document.getElementById('btn') !== null",
                lambda v, _r=result: _r.append(v),
            )
            for _ in range(20):
                QApplication.processEvents()
                time.sleep(0.01)
            if result and result[0]:
                break
            time.sleep(0.05)

        assert result and result[0], "Button not found in DOM"

        # Click via runJavaScript
        wv.page().runJavaScript("document.getElementById('btn').click()")
        for _ in range(20):
            QApplication.processEvents()
            time.sleep(0.01)

        # Check result
        clicked = []
        wv.page().runJavaScript(
            "document.getElementById('result').textContent",
            lambda v: clicked.append(v),
        )
        for _ in range(20):
            QApplication.processEvents()
            time.sleep(0.01)

        assert clicked and clicked[0] == "clicked", f"Expected 'clicked', got {clicked}"

        wv.close()
        QApplication.processEvents()

    def test_click_via_eval(self, anki_mw, qtbot) -> None:
        """Click a button using webview.eval('btn.click()')."""
        from aqt.webview import AnkiWebView

        wv = AnkiWebView(parent=anki_mw)
        qtbot.addWidget(wv)

        html = """
        <html><body>
        <div id="result">not clicked</div>
        <button id="btn" onclick="document.getElementById('result').textContent = 'clicked'">
            Click Me
        </button>
        </body></html>
        """
        wv.setHtml(html)
        wv.show()

        # Wait for page to load
        deadline = time.time() + 5.0
        while time.time() < deadline:
            result = []
            wv.page().runJavaScript(
                "document.getElementById('btn') !== null",
                lambda v, _r=result: _r.append(v),
            )
            for _ in range(20):
                QApplication.processEvents()
                time.sleep(0.01)
            if result and result[0]:
                break
            time.sleep(0.05)

        assert result and result[0], "Button not found in DOM"

        # Click via eval (uses AnkiWebView queue)
        wv.eval("document.getElementById('btn').click()")
        # Give time for the queued eval to execute
        for _ in range(50):
            QApplication.processEvents()
            time.sleep(0.02)

        # Check result
        clicked = []
        wv.page().runJavaScript(
            "document.getElementById('result').textContent",
            lambda v: clicked.append(v),
        )
        for _ in range(20):
            QApplication.processEvents()
            time.sleep(0.01)

        assert clicked and clicked[0] == "clicked", f"Expected 'clicked', got {clicked}"

        wv.close()
        QApplication.processEvents()

    def test_click_via_pycmd_roundtrip(self, anki_mw, qtbot) -> None:
        """Full roundtrip: JS calls pycmd → Python handles → eval sends JS back → DOM updates."""
        from aqt.webview import AnkiWebView

        wv = AnkiWebView(parent=anki_mw)
        qtbot.addWidget(wv)

        html = """
        <html><body>
        <div id="result">waiting</div>
        <script>
        function handleResponse(data) {
            document.getElementById('result').textContent = 'got: ' + data;
        }
        </script>
        </body></html>
        """
        wv.setHtml(html)
        wv.show()

        # Set up bridge handler that sends a response back
        received_cmds = []
        def bridge_handler(cmd):
            received_cmds.append(cmd)
            if cmd == "test_ping":
                wv.eval("handleResponse('pong')")

        wv.set_bridge_command(bridge_handler, wv)

        # Wait for page to load
        deadline = time.time() + 5.0
        while time.time() < deadline:
            result = []
            wv.page().runJavaScript(
                "document.getElementById('result') !== null",
                lambda v, _r=result: _r.append(v),
            )
            for _ in range(20):
                QApplication.processEvents()
                time.sleep(0.01)
            if result and result[0]:
                break
            time.sleep(0.05)

        # Send pycmd from JS
        wv.page().runJavaScript("pycmd('test_ping')")

        # Wait for the roundtrip
        for _ in range(100):
            QApplication.processEvents()
            time.sleep(0.02)

        # Check if pycmd was received
        assert "test_ping" in received_cmds, f"pycmd not received, got: {received_cmds}"

        # Check if the response reached the DOM
        dom_result = []
        wv.page().runJavaScript(
            "document.getElementById('result').textContent",
            lambda v: dom_result.append(v),
        )
        for _ in range(20):
            QApplication.processEvents()
            time.sleep(0.01)

        assert dom_result and dom_result[0] == "got: pong", f"Expected 'got: pong', got {dom_result}"

        wv.close()
        QApplication.processEvents()
