"""Minimal local HTTP server that speaks the OpenAI Chat Completions protocol.

Used by e2e tests to exercise the full HTTP stack (URL construction, headers,
error parsing) without making real API calls or incurring network costs.

Can also be run standalone for manual development testing with the "Local
(test server)" provider in the add-on settings:

    python e2e/local_llm_server.py
"""

from __future__ import annotations

import http.server
import json
import threading
from typing import Any

_DEFAULT_RESPONSE: tuple = ("ok", "Es war einmal ein Test.")


class _Handler(http.server.BaseHTTPRequestHandler):
    """Minimal OpenAI-compatible HTTP handler."""

    server: "_LLMHTTPServer"

    def log_message(self, format: str, *args: Any) -> None:  # type: ignore[override]
        """Suppress default access log output during tests."""

    def do_POST(self) -> None:
        if self.path == "/v1/chat/completions":
            self._handle_completions()
        else:
            self.send_response(404)
            self.end_headers()

    def _handle_completions(self) -> None:
        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length)

        llm_server = self.server  # type: ignore[assignment]
        llm_server.last_request_body = raw_body.decode("utf-8")
        try:
            llm_server.last_request_json = json.loads(llm_server.last_request_body)
        except json.JSONDecodeError:
            llm_server.last_request_json = None
        item: tuple = llm_server.response

        kind = item[0]
        if kind == "ok":
            content = str(item[1])
            body = json.dumps(
                {"choices": [{"message": {"content": content}}]}
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif kind == "error":
            status = int(item[1])
            error_body = item[2]
            body = json.dumps(error_body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)


class _LLMHTTPServer(http.server.HTTPServer):
    """HTTPServer that carries a sticky response (not a queue)."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.response: tuple = _DEFAULT_RESPONSE
        self.last_request_body: str | None = None
        self.last_request_json: dict[str, Any] | None = None


class LocalLLMServer:
    """Minimal local HTTP server mimicking the OpenAI Chat Completions API.

    Usage in tests::

        server = LocalLLMServer()
        server.start()
        server.set_response("Once upon a time...")
        # ... make HTTP calls to server.base_url ...
        server.stop()

    Responses are *sticky*: every request gets the same response until
    ``set_response``, ``set_error``, or ``reset`` is called.  This avoids
    race conditions when a session-scoped server is shared across
    function-scoped tests with background daemon threads.
    """

    def __init__(self) -> None:
        self._server: _LLMHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Bind to a free OS-assigned port and start serving in a daemon thread."""
        self._server = _LLMHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(
            target=self._server.serve_forever, daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        """Shut down the server and join the background thread."""
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def set_response(self, content: str) -> None:
        """Set the sticky 200 OK response with *content* as the assistant message."""
        assert self._server is not None
        self._server.response = ("ok", content)

    def set_error(self, status: int, body: dict) -> None:
        """Set the sticky HTTP error response with *status* and JSON *body*."""
        assert self._server is not None
        self._server.response = ("error", status, body)

    def reset(self) -> None:
        """Restore the default success response."""
        if self._server is not None:
            self._server.response = _DEFAULT_RESPONSE
            self._server.last_request_body = None
            self._server.last_request_json = None

    @property
    def last_request_body(self) -> str | None:
        """Return the most recent raw request body sent to the test server."""
        assert self._server is not None
        return self._server.last_request_body

    @property
    def last_request_json(self) -> dict[str, Any] | None:
        """Return the most recent parsed request JSON sent to the test server."""
        assert self._server is not None
        return self._server.last_request_json

    @property
    def base_url(self) -> str:
        """Return ``http://127.0.0.1:{port}/v1``."""
        assert self._server is not None
        port = self._server.server_address[1]
        return f"http://127.0.0.1:{port}/v1"


if __name__ == "__main__":
    import time

    srv = LocalLLMServer()
    srv.start()
    print(f"Local LLM server running at {srv.base_url}")
    print("Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        srv.stop()
