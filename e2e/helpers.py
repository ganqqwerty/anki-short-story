"""Shared polling and callback helpers for E2E tests."""

from __future__ import annotations

import json
import time
from typing import Any, Callable

from PyQt6.QtWidgets import QApplication

DEFAULT_E2E_TIMEOUT = 2.0


def _run_event_loop_step() -> None:
    QApplication.processEvents()
    time.sleep(0.01)


def wait_for_js(dialog, expr: str, timeout: float = DEFAULT_E2E_TIMEOUT):
    """Evaluate a JS expression until it returns a non-None value."""
    result = [None]

    def _capture(value):
        result[0] = value

    deadline = time.time() + timeout
    while time.time() < deadline:
        result[0] = None
        dialog.run_js(expr, _capture)
        inner_deadline = time.time() + 0.25
        while result[0] is None and time.time() < inner_deadline:
            _run_event_loop_step()
        if result[0] is not None:
            return result[0]
        _run_event_loop_step()
    raise TimeoutError(f"Timed out waiting for JS result: {expr}")


def wait_for_js_condition(
    dialog,
    expr: str,
    predicate: Callable[[Any], bool] = bool,
    timeout: float = DEFAULT_E2E_TIMEOUT,
):
    """Poll a JS expression until ``predicate(result)`` returns True.

    Returns the result that satisfied the predicate. Raises ``TimeoutError``
    if the predicate is never satisfied within ``timeout`` seconds. The
    default predicate is :class:`bool`, i.e. wait until the JS result is
    truthy.
    """
    deadline = time.time() + timeout
    last_result: Any = None
    while time.time() < deadline:
        remaining = max(0.01, deadline - time.time())
        try:
            result = wait_for_js(dialog, expr, timeout=min(0.5, remaining))
            last_result = result
            if predicate(result):
                return result
        except TimeoutError:
            # Inner poll got no JS callback yet — keep the outer loop alive.
            pass
        _run_event_loop_step()
    raise TimeoutError(
        f"Condition not met within {timeout}s for: {expr} "
        f"(last result: {last_result!r})"
    )


def wait_for_selector(dialog, selector: str, timeout: float = DEFAULT_E2E_TIMEOUT) -> bool:
    """Poll until ``document.querySelector(selector)`` returns an element."""
    deadline = time.time() + timeout
    expr = f"document.querySelector({json.dumps(selector)}) !== null"
    while time.time() < deadline:
        if wait_for_js(dialog, expr, timeout=min(0.5, timeout)):
            return True
        _run_event_loop_step()
    raise TimeoutError(f"Timed out waiting for selector: {selector}")


def click_selector(dialog, selector: str, timeout: float = DEFAULT_E2E_TIMEOUT) -> None:
    """Wait for a selector, then click it in the webview."""
    wait_for_selector(dialog, selector, timeout=timeout)
    dialog.run_js(
        f"document.querySelector({json.dumps(selector)})?.click()"
    )
    _run_event_loop_step()


def parse_async_done_payload(calls: list[str]) -> dict | None:
    """Parse the first ``window.onAsyncDone(...)`` payload from eval calls."""
    prefix = "window.onAsyncDone("
    for call in calls:
        if call.startswith(prefix) and call.endswith(")"):
            return json.loads(call[len(prefix):-1])
    return None
