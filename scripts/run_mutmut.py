#!/usr/bin/env python3
"""Run mutmut via its canonical module name.

Running ``python -m mutmut`` loads the tool as ``__main__``. Mutmut-instrumented
code imports ``mutmut.__main__`` to record trampoline hits, which causes the
module to be executed a second time under a different name on macOS/Python 3.13.
That second import re-runs ``set_start_method('fork')`` and crashes.

Importing ``mutmut.__main__`` first and invoking its Click entrypoint keeps the
module registered under the same name that the trampolines later import.
"""

from __future__ import annotations

import sys

import mutmut.__main__ as mutmut_main


def main() -> int:
    """Dispatch to mutmut's Click CLI using the existing argv."""
    mutmut_main.cli.main(args=sys.argv[1:], prog_name="mutmut", standalone_mode=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
