#!/usr/bin/env python3
"""Cross-platform task runner for anki-short-story development.

Auto-discovers Anki's bundled Python and provides commands for testing,
linting, type checking, and more. Zero external dependencies — uses only
the Python standard library.

Usage:
    python3 scripts/dev.py setup       # one-time: install dev deps, symlink, npm install
    python3 scripts/dev.py test        # unit + architecture tests
    python3 scripts/dev.py test-e2e    # e2e tests
    python3 scripts/dev.py lint        # ruff linter
    python3 scripts/dev.py typecheck   # mypy
    python3 scripts/dev.py arch        # import-linter contracts
    python3 scripts/dev.py complexity  # radon complexity check
    python3 scripts/dev.py deadcode    # vulture dead code detection
    python3 scripts/dev.py security    # bandit security linter
    python3 scripts/dev.py deps        # deptry dependency checking
    python3 scripts/dev.py check       # full QC: lint + typecheck + security + deadcode + deps + arch + test + svelte
    python3 scripts/dev.py coverage    # tests with coverage report
    python3 scripts/dev.py sonar       # SonarQube analysis (needs SONAR_TOKEN)
    python3 scripts/dev.py muttest     # mutation testing (slow, opt-in)
    python3 scripts/dev.py build       # build Svelte settings bundle
    python3 scripts/dev.py build-ui    # same (alias)
    python3 scripts/dev.py test-svelte # Svelte UI tests
    python3 scripts/dev.py config-schema # validate config.json against JSON Schema
    python3 scripts/dev.py info        # print discovered paths
    python3 scripts/dev.py help        # list commands
"""

from __future__ import annotations

import os
import platform
import queue
import shlex
import shutil
import subprocess
import sys
import textwrap
import threading
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON_DIR = ROOT / "addon" / "anki_short_story"
SETTINGS_UI_DIR = ROOT / "settings_ui"
STORY_UI_DIR = ROOT / "story_ui"
ADDON_SYMLINK_ID = "1000000001"

# Dev dependencies to install into Anki's Python (pytest/PyQt6/aqt/anki are
# already bundled with Anki).
DEV_DEPS = [
    "pytest-cov", "pytest-qt", "ruff", "mypy", "radon", "import-linter",
    "deptry", "vulture", "bandit", "pytest-randomly", "mutmut",
    "jsonschema",
]


# ---------------------------------------------------------------------------
# .env file parsing
# ---------------------------------------------------------------------------

def _load_dotenv() -> dict[str, str]:
    """Read .env file from project root (simple key=value, skip comments)."""
    env_file = ROOT / ".env"
    if not env_file.is_file():
        return {}
    result: dict[str, str] = {}
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        # Strip surrounding quotes
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        result[key] = value
    return result


# ---------------------------------------------------------------------------
# Anki Python discovery
# ---------------------------------------------------------------------------

def _candidate_paths() -> list[Path]:
    """Return platform-specific candidate paths for Anki's bundled Python."""
    system = platform.system()
    if system == "Darwin":
        base = Path.home() / "Library" / "Application Support"
        return [base / "AnkiProgramFiles" / ".venv" / "bin" / "python3"]
    elif system == "Linux":
        return [
            Path.home() / ".local" / "share" / "AnkiProgramFiles" / ".venv" / "bin" / "python3",
            # Flatpak
            Path.home() / ".var" / "app" / "net.ankiweb.Anki" / "data" / "AnkiProgramFiles" / ".venv" / "bin" / "python3",
        ]
    elif system == "Windows":
        appdata = os.environ.get("APPDATA", "")
        if appdata:
            return [Path(appdata) / "AnkiProgramFiles" / ".venv" / "Scripts" / "python.exe"]
    return []


def _validate_python(python: Path) -> bool:
    """Check that the given Python can import anki."""
    if not python.is_file():
        return False
    try:
        result = subprocess.run(
            [str(python), "-c", "import anki"],
            capture_output=True,
            timeout=15,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _find_anki_python() -> Path:
    """Discover Anki's bundled Python. Exits with a helpful message on failure."""
    dotenv = _load_dotenv()

    # 1. ANKI_PYTHON env var (real env overrides .env file)
    env_value = os.environ.get("ANKI_PYTHON") or dotenv.get("ANKI_PYTHON")
    if env_value:
        candidate = Path(env_value).expanduser()
        if _validate_python(candidate):
            return candidate
        _die(
            f"ANKI_PYTHON is set to {env_value!r} but it doesn't work.\n"
            f"  File exists: {candidate.is_file()}\n"
            f"  Ensure Anki 25.x is installed and has been launched at least once."
        )

    # 2. Platform-specific well-known paths
    for candidate in _candidate_paths():
        if _validate_python(candidate):
            return candidate

    # 3. Not found — helpful error
    system = platform.system()
    paths_tried = "\n".join(f"  - {p}" for p in _candidate_paths())
    _die(
        f"Could not find Anki's bundled Python.\n\n"
        f"Paths tried ({system}):\n{paths_tried}\n\n"
        f"To fix:\n"
        f"  1. Install Anki 25.x from https://apps.ankiweb.net/ and launch it once.\n"
        f"  2. Or set ANKI_PYTHON in a .env file (see .env.example):\n"
        f"     cp .env.example .env\n"
        f"     # edit .env and set the path to Anki's Python"
    )
    raise SystemExit(1)  # unreachable, satisfies type checker


def _anki_bin_dir(anki_python: Path) -> Path:
    """Return the bin/ (or Scripts/) directory containing Anki's tools."""
    return anki_python.parent


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _die(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    raise SystemExit(1)


def _read_seconds_env(name: str, default: float) -> float:
    """Read a positive float from the environment, falling back on invalid input."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError:
        print(f"[dev] ignoring invalid {name}={raw!r}; using {default}", file=sys.stderr)
        return default
    return value if value > 0 else 0.0


def _format_duration(seconds: float) -> str:
    total = int(seconds)
    minutes, secs = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h {minutes}m {secs}s"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def _print_run_header(
    rendered_cmd: str,
    run_cwd: Path,
    env: dict[str, str] | None,
    label: str | None,
    idle_warning_s: float,
    idle_timeout_s: float,
) -> None:
    """Print command metadata before streaming output."""
    print(f"\n[dev] {label or 'running command'}")
    print(f"[dev] cwd: {run_cwd}")
    print(f"[dev] cmd: {rendered_cmd}")
    if env:
        env_preview = ", ".join(f"{key}={value}" for key, value in sorted(env.items()))
        print(f"[dev] env: {env_preview}")
    print("[dev] output: live")
    if idle_warning_s:
        print(f"[dev] idle warning: {_format_duration(idle_warning_s)} without output")
    if idle_timeout_s:
        print(f"[dev] idle timeout: {_format_duration(idle_timeout_s)} without output")


def _handle_idle_warning(
    *,
    now: float,
    start: float,
    last_output: float,
    next_warning: float,
    idle_warning_s: float,
) -> float:
    """Emit the periodic idle warning and return the next warning deadline."""
    if idle_warning_s and now >= next_warning:
        idle_for = now - last_output
        print(
            f"[dev] still waiting: no output for {_format_duration(idle_for)} "
            f"(elapsed {_format_duration(now - start)})"
        )
        return now + idle_warning_s
    return next_warning


def _terminate_process_after_idle(
    process: subprocess.Popen[str],
    *,
    idle_for: float,
    terminate_grace_s: float,
) -> None:
    """Terminate a hung process after the configured idle timeout."""
    print(
        f"[dev] idle timeout reached after {_format_duration(idle_for)}; "
        "terminating command...",
        file=sys.stderr,
    )
    process.terminate()
    try:
        process.wait(timeout=terminate_grace_s)
    except subprocess.TimeoutExpired:
        print("[dev] command ignored terminate; killing now.", file=sys.stderr)
        process.kill()


def _handle_idle_queue_wait(
    *,
    output_queue: queue.Queue[str | None],
    process: subprocess.Popen[str],
    start: float,
    last_output: float,
    next_warning: float,
    stream_closed: bool,
    idle_warning_s: float,
    idle_timeout_s: float,
    terminate_grace_s: float,
) -> tuple[bool, bool, bool, float, float]:
    """Handle a one-second queue wait with idle warning/timeout behavior."""
    try:
        line = output_queue.get(timeout=1)
    except queue.Empty:
        now = time.monotonic()
        idle_for = now - last_output
        next_warning = _handle_idle_warning(
            now=now,
            start=start,
            last_output=last_output,
            next_warning=next_warning,
            idle_warning_s=idle_warning_s,
        )
        if idle_timeout_s and idle_for >= idle_timeout_s and process.poll() is None:
            _terminate_process_after_idle(
                process,
                idle_for=idle_for,
                terminate_grace_s=terminate_grace_s,
            )
            return False, True, stream_closed, last_output, next_warning
        if stream_closed and process.poll() is not None:
            return True, False, stream_closed, last_output, next_warning
        return False, False, stream_closed, last_output, next_warning
    if line is None:
        if process.poll() is not None:
            return True, False, True, last_output, next_warning
        return False, False, True, last_output, next_warning

    sys.stdout.write(line)
    sys.stdout.flush()
    last_output = time.monotonic()
    next_warning = last_output + idle_warning_s if idle_warning_s else float("inf")
    return False, False, stream_closed, last_output, next_warning


def _run(
    cmd: list[str],
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
    *,
    label: str | None = None,
    idle_warning_s: float | None = None,
    idle_timeout_s: float | None = None,
) -> int:
    """Run a command with live streamed output and idle detection."""
    run_cwd = cwd or ROOT
    merged_env = {**os.environ, **env} if env else None
    if idle_warning_s is None:
        idle_warning_s = _read_seconds_env("DEV_IDLE_WARNING_SECS", 30.0)
    if idle_timeout_s is None:
        idle_timeout_s = _read_seconds_env("DEV_IDLE_TIMEOUT_SECS", 300.0)
    terminate_grace_s = _read_seconds_env("DEV_TERMINATE_GRACE_SECS", 5.0)
    rendered_cmd = shlex.join(str(part) for part in cmd)

    _print_run_header(
        rendered_cmd,
        run_cwd,
        env,
        label,
        idle_warning_s,
        idle_timeout_s,
    )

    process = subprocess.Popen(
        [str(part) for part in cmd],
        cwd=run_cwd,
        env=merged_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    assert process.stdout is not None
    output_queue: queue.Queue[str | None] = queue.Queue()

    def _pump_output() -> None:
        try:
            for line in iter(process.stdout.readline, ""):
                output_queue.put(line)
        finally:
            process.stdout.close()
            output_queue.put(None)

    reader = threading.Thread(target=_pump_output, daemon=True)
    reader.start()

    start = time.monotonic()
    last_output = start
    next_warning = start + idle_warning_s if idle_warning_s else float("inf")
    stream_closed = False
    interrupted_for_idle = False

    while True:
        should_break, timed_out, stream_closed, last_output, next_warning = _handle_idle_queue_wait(
            output_queue=output_queue,
            process=process,
            start=start,
            last_output=last_output,
            next_warning=next_warning,
            stream_closed=stream_closed,
            idle_warning_s=idle_warning_s,
            idle_timeout_s=idle_timeout_s,
            terminate_grace_s=terminate_grace_s,
        )
        if timed_out:
            interrupted_for_idle = True
            continue
        if should_break:
            break

    rc = process.wait()
    reader.join(timeout=1)
    elapsed = time.monotonic() - start
    status = "terminated after idle timeout" if interrupted_for_idle else f"finished with exit code {rc}"
    print(f"[dev] {status} in {_format_duration(elapsed)}")
    return rc


def _pytest_args(target: str, *, collect_only: bool = False) -> list[str]:
    """Return a verbose pytest invocation for a target path."""
    target_args = [target]
    if target == "e2e/":
        # On macOS, a bare existing path like ``e2e/`` can be translated by Qt
        # into a FileOpen event on the Anki app, which makes Anki try to import
        # it as a deck/file and show "Unsupported file type." ``--pyargs``
        # avoids passing a filesystem path on the command line while still
        # collecting the same package.
        target_args = ["--pyargs", "e2e"]

    args = [
        "pytest",
        *target_args,
        "-vv",
        "--durations=20",
        "-o",
        "console_output_style=progress-even-when-capture-no",
    ]
    if collect_only:
        args.append("--collect-only")
    else:
        args.extend(["-s", "--setup-show", "-o", "log_cli=true", "-o", "log_cli_level=INFO"])
    return args


def _probe_import_sequence(target: str, *, label: str, anki_python: Path) -> None:
    """Probe conftest and test-module imports one by one after collection failure."""
    target_path = ROOT / target.rstrip("/")
    if not target_path.exists():
        print(f"[dev] import probe skipped: {target_path} does not exist", file=sys.stderr)
        return

    timeout_s = _read_seconds_env("DEV_IMPORT_PROBE_TIMEOUT_SECS", 15.0)
    conftests = sorted(target_path.rglob("conftest.py"))
    test_files = sorted(target_path.rglob("test_*.py"))
    if not conftests and not test_files:
        print(f"[dev] import probe skipped: no python test files found under {target_path}", file=sys.stderr)
        return

    print(
        f"[dev] import probe for {label}: {len(conftests)} conftest file(s), "
        f"{len(test_files)} test file(s), timeout {_format_duration(timeout_s)} per file"
    )

    helper_code = textwrap.dedent(
        """
        import importlib.util
        import os
        import sys
        from pathlib import Path

        root = Path(sys.argv[1])
        conftest_arg = sys.argv[2]
        target = Path(sys.argv[3])

        sys.path.insert(0, str(root))

        loaded_conftests = []
        if conftest_arg:
            for index, raw_path in enumerate(conftest_arg.split(os.pathsep)):
                path = Path(raw_path)
                spec = importlib.util.spec_from_file_location(f"_dev_probe_conftest_{index}", path)
                if spec is None or spec.loader is None:
                    raise RuntimeError(f"Could not load conftest: {path}")
                module = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = module
                spec.loader.exec_module(module)
                loaded_conftests.append(str(path))

        spec = importlib.util.spec_from_file_location(f"_dev_probe_target_{target.stem}", target)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Could not load target: {target}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        print(f"[probe] imported {target} with {len(loaded_conftests)} conftest dependency(ies)")
        """
    )

    conftest_str = os.pathsep.join(str(path) for path in conftests)

    for index, path in enumerate([*conftests, *test_files], start=1):
        relative = path.relative_to(ROOT)
        print(f"[dev] probe {index}/{len(conftests) + len(test_files)}: {relative}")
        started = time.monotonic()
        try:
            result = subprocess.run(
                [
                    str(anki_python),
                    "-c",
                    helper_code,
                    str(ROOT),
                    conftest_str if path.name != "conftest.py" else "",
                    str(path),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired:
            elapsed = _format_duration(time.monotonic() - started)
            print(f"[dev] probe TIMEOUT after {elapsed}: {relative}", file=sys.stderr)
            return

        elapsed = _format_duration(time.monotonic() - started)
        if result.stdout:
            print(result.stdout.rstrip())
        if result.returncode == 0:
            print(f"[dev] probe OK in {elapsed}: {relative}")
            continue

        print(f"[dev] probe FAILED in {elapsed}: {relative}", file=sys.stderr)
        if result.stderr:
            print(result.stderr.rstrip(), file=sys.stderr)
        return

    print("[dev] import probe completed; module imports are not the obvious source of the stall.")


def _run_pytest(target: str, *, label: str) -> int:
    """Run pytest in two phases so collection hangs fail fast and are visible."""
    anki_python = _find_anki_python()

    collect_warning_s = _read_seconds_env("DEV_PYTEST_COLLECT_WARNING_SECS", 10.0)
    collect_timeout_s = _read_seconds_env("DEV_PYTEST_COLLECT_TIMEOUT_SECS", 60.0)

    rc = _run(
        [str(anki_python), "-m", *_pytest_args(target, collect_only=True)],
        label=f"{label} (collect)",
        idle_warning_s=collect_warning_s,
        idle_timeout_s=collect_timeout_s,
    )
    if rc != 0:
        print(
            "[dev] pytest collection did not finish cleanly; skipping test execution.",
            file=sys.stderr,
        )
        _probe_import_sequence(target, label=label, anki_python=anki_python)
        return rc

    return _run(
        [str(anki_python), "-m", *_pytest_args(target)],
        label=f"{label} (run)",
    )


def _find_running_anki_processes() -> list[str]:
    """Return human-readable rows for standalone Anki processes already running."""
    if platform.system() == "Windows":
        return []

    try:
        result = subprocess.run(
            ["ps", "-axo", "pid=,comm=,args="],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []

    if result.returncode != 0:
        return []

    matches: list[str] = []
    current_pid = os.getpid()
    for raw_line in result.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split(None, 2)
        if len(parts) < 2:
            continue
        try:
            pid = int(parts[0])
        except ValueError:
            continue
        if pid == current_pid:
            continue

        command = Path(parts[1]).name.lower()
        args = parts[2].lower() if len(parts) > 2 else ""
        first_arg = Path(parts[2].split(None, 1)[0]).name.lower() if len(parts) > 2 and parts[2] else ""
        if command == "anki" or first_arg == "anki" or "/anki.app/contents/macos/anki" in args:
            matches.append(line)
    return matches


def _ensure_no_running_anki_for_e2e() -> int:
    """Fail early when a standalone Anki app would interfere with E2E startup."""
    if os.environ.get("ANKI_E2E_ALLOW_RUNNING_INSTANCE") == "1":
        print("[dev] skipping Anki-process preflight because ANKI_E2E_ALLOW_RUNNING_INSTANCE=1")
        return 0

    running = _find_running_anki_processes()
    if not running:
        return 0

    print(
        "ERROR: Standalone Anki appears to already be running.\n"
        "E2E needs a fresh runtime and can otherwise fail with 'Already running; reusing existing instance' "
        "or a missing real aqt.AnkiApp.\n"
        "Close Anki and rerun `python3 scripts/dev.py test-e2e`.\n"
        "If you intentionally want to bypass this guard, set ANKI_E2E_ALLOW_RUNNING_INSTANCE=1.",
        file=sys.stderr,
    )
    for row in running:
        print(f"  {row}", file=sys.stderr)
    return 1


def _run_ui_script(ui_dir: Path, *, script: str, label: str, missing_label: str) -> int:
    """Run a package.json script for one of the Svelte UI workspaces."""
    if not ui_dir.is_dir():
        print(f"{ui_dir.name}/ not found — skipping {missing_label}.")
        return 0
    node_modules = ui_dir / "node_modules"
    if not node_modules.is_dir():
        print(f"{ui_dir.name}/node_modules not found — skipping {missing_label}.")
        print("  Run: python3 scripts/dev.py setup")
        return 0
    return _run(["npm", "run", script], cwd=ui_dir, label=label)



# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def _setup_addon_symlink() -> None:
    """Create add-on symlink in Anki's addons21 directory."""
    print("\n--- Add-on symlink ---")
    system = platform.system()
    if system == "Darwin":
        addons_dir = Path.home() / "Library" / "Application Support" / "Anki2" / "addons21"
    elif system == "Linux":
        addons_dir = Path.home() / ".local" / "share" / "Anki2" / "addons21"
    else:
        addons_dir = None

    if addons_dir and addons_dir.is_dir():
        link = addons_dir / ADDON_SYMLINK_ID
        if link.is_symlink() or link.exists():
            print(f"  Already exists: {link}")
        else:
            link.symlink_to(ADDON_DIR)
            print(f"  Created: {link} -> {ADDON_DIR}")
    elif addons_dir:
        print(f"  Skipped: {addons_dir} does not exist (launch Anki once first)")
    else:
        print(f"  Skipped: symlink creation not supported on {system} (create manually)")


def cmd_setup() -> int:
    """One-time setup: install dev deps, create symlink, npm install."""
    anki_python = _find_anki_python()
    print(f"Anki Python: {anki_python}")

    # 1. Install dev dependencies
    print("\n--- Installing dev dependencies ---")
    rc = _run(
        [str(anki_python), "-m", "pip", "install"] + DEV_DEPS,
        label="installing Python dev dependencies",
    )
    if rc != 0:
        print("WARNING: Some dev dependencies failed to install.", file=sys.stderr)
    else:
        print(f"  Installed: {', '.join(DEV_DEPS)}")

    # 2. Create add-on symlink
    _setup_addon_symlink()

    # 3+4. npm install for UI projects
    for label, ui_dir in [("Settings UI", SETTINGS_UI_DIR), ("Story UI", STORY_UI_DIR)]:
        print(f"\n--- {label} (npm) ---")
        if ui_dir.is_dir() and shutil.which("npm"):
            rc = _run(
                ["npm", "install", "--legacy-peer-deps"],
                cwd=ui_dir,
                label=f"{label} npm install",
            )
            if rc != 0:
                print("WARNING: npm install failed.", file=sys.stderr)
            else:
                print("  npm dependencies installed.")
        elif not ui_dir.is_dir():
            print(f"  Skipped: {ui_dir.name}/ not found.")
        else:
            print(f"  Skipped: npm not found (optional — only needed for {label}).")

    print("\n--- Setup complete ---")
    return 0


def cmd_test() -> int:
    return _run_pytest("tests/", label="python tests")


def cmd_test_e2e() -> int:
    preflight_rc = _ensure_no_running_anki_for_e2e()
    if preflight_rc != 0:
        return preflight_rc
    return _run_pytest("e2e/", label="python e2e tests")


def cmd_lint() -> int:
    anki_python = _find_anki_python()
    return _run([str(anki_python), "-m", "ruff", "check"], label="ruff lint")


def cmd_typecheck() -> int:
    anki_python = _find_anki_python()
    return _run([str(anki_python), "-m", "mypy"], label="mypy typecheck")


def cmd_arch() -> int:
    anki_python = _find_anki_python()
    bin_dir = _anki_bin_dir(anki_python)
    lint_imports = bin_dir / "lint-imports"
    if not lint_imports.is_file():
        _die(f"lint-imports not found at {lint_imports}. Run: python3 scripts/dev.py setup")
    return _run([str(lint_imports)], env={"PYTHONPATH": "addon"}, label="import-linter architecture check")


def cmd_complexity() -> int:
    anki_python = _find_anki_python()
    return _run([
        str(anki_python), "-m", "radon", "cc",
        "addon/anki_short_story/",
        "--min", "C",
        "--ignore", "vendor",
        "--show-complexity",
    ], label="radon complexity")


def cmd_deadcode() -> int:
    """Find dead code with vulture."""
    anki_python = _find_anki_python()
    paths = ["addon/anki_short_story/"]
    whitelist = ROOT / "vulture_whitelist.py"
    if whitelist.is_file():
        paths.append(str(whitelist))
    return _run([
        str(anki_python), "-m", "vulture",
        *paths,
        "--exclude", "vendor",
        "--min-confidence", "80",
    ], label="vulture deadcode")


def cmd_security() -> int:
    """Run bandit security linter."""
    anki_python = _find_anki_python()
    return _run([
        str(anki_python), "-m", "bandit",
        "-r", "addon/anki_short_story/",
        "--exclude", "addon/anki_short_story/vendor",
        "-c", "pyproject.toml",
    ], label="bandit security")


def cmd_deps() -> int:
    """Check for unused/missing dependencies."""
    anki_python = _find_anki_python()
    return _run([str(anki_python), "-m", "deptry", "."], label="deptry dependency check")


def cmd_muttest() -> int:
    """Run mutation testing (slow, opt-in). Pass extra args after --."""
    anki_python = _find_anki_python()
    extra = sys.argv[2:]
    return _run(
        [str(anki_python), "scripts/run_mutmut.py", "run"] + extra,
        label="mutmut mutation testing",
    )


def cmd_coverage() -> int:
    anki_python = _find_anki_python()
    return _run([
        str(anki_python), "-m", "pytest", "tests/",
        "--cov", "--cov-report=term-missing",
    ], label="python coverage")


def cmd_sonar() -> int:
    """Generate coverage XML and run sonar-scanner."""
    anki_python = _find_anki_python()
    scanner_path = shutil.which("sonar-scanner")
    if not scanner_path:
        _die("sonar-scanner not found. Install: brew install sonar-scanner")
    scanner: str = scanner_path
    dotenv = _load_dotenv()
    # Prefer the repo-local .env token when present so a stale shell export
    # does not silently break local SonarQube runs for this project.
    token = dotenv.get("SONAR_TOKEN") or os.environ.get("SONAR_TOKEN")
    if not token:
        _die("SONAR_TOKEN not set. Add it to .env or export it. Generate at http://localhost:9000.")
    # Generate coverage XML (proceed to scanner even if some tests fail)
    coverage_xml = ROOT / "coverage.xml"
    _run([
        str(anki_python), "-m", "pytest", "tests/",
        "--cov", "--cov-report=xml",
    ], label="python coverage for sonar")
    if not coverage_xml.is_file():
        print("WARNING: coverage.xml not generated, sonar will run without coverage data.")
    return _run([scanner], env={"SONAR_TOKEN": token}, label="sonar-scanner analysis")


def cmd_check() -> int:
    """Full QC: config-schema + lint + typecheck + security + deadcode + deps + arch + test + UI coverage + sonar.

    All steps run regardless of failures. The final exit code is non-zero if
    any step failed.
    """
    steps: list[tuple[str, Callable[[], int]]] = [
        ("config-schema", cmd_config_schema),
        ("lint", cmd_lint),
        ("typecheck", cmd_typecheck),
        ("security", cmd_security),
        ("deadcode", cmd_deadcode),
        ("deps", cmd_deps),
        ("arch", cmd_arch),
        ("test", cmd_test),
        ("test-svelte-coverage", cmd_test_svelte_coverage),
        ("test-story-svelte-coverage", cmd_test_story_svelte_coverage),
        ("sonar", cmd_sonar),
    ]
    failed: list[str] = []
    for index, (name, func) in enumerate(steps, start=1):
        print(f"\n{'='*60}")
        print(f"  Step {index}/{len(steps)}: {name}")
        print(f"{'='*60}\n")
        rc = func()
        if rc != 0:
            failed.append(name)
            print(f"\n  FAILED: {name}")
    print(f"\n{'='*60}")
    if failed:
        print(f"  {len(failed)} step(s) failed: {', '.join(failed)}")
    else:
        print("  All checks passed!")
    print(f"{'='*60}")
    return 1 if failed else 0


def cmd_config_schema() -> int:
    """Validate config.json against config.schema.json."""
    anki_python = _find_anki_python()
    return _run(
        [str(anki_python), "scripts/config_schema_validate.py"],
        label="config schema validation",
    )


def cmd_build_ui() -> int:
    if not SETTINGS_UI_DIR.is_dir():
        _die("settings_ui/ directory not found.")
    if not shutil.which("npm"):
        _die("npm not found. Install Node.js 18+.")
    return _run(["npm", "run", "build"], cwd=SETTINGS_UI_DIR, label="settings UI build")


def cmd_build_story() -> int:
    if not STORY_UI_DIR.is_dir():
        _die("story_ui/ directory not found.")
    if not shutil.which("npm"):
        _die("npm not found. Install Node.js 18+.")
    return _run(["npm", "run", "build"], cwd=STORY_UI_DIR, label="story UI build")


def cmd_build() -> int:
    rc = cmd_build_ui()
    if rc != 0:
        return rc
    return cmd_build_story()


def cmd_test_svelte() -> int:
    return _run_ui_script(
        SETTINGS_UI_DIR,
        script="test",
        label="settings UI tests",
        missing_label="settings UI tests",
    )


def cmd_test_story_svelte() -> int:
    return _run_ui_script(
        STORY_UI_DIR,
        script="test",
        label="story UI tests",
        missing_label="story UI tests",
    )


def cmd_test_svelte_coverage() -> int:
    return _run_ui_script(
        SETTINGS_UI_DIR,
        script="test:coverage",
        label="settings UI coverage",
        missing_label="settings UI coverage",
    )


def cmd_test_story_svelte_coverage() -> int:
    return _run_ui_script(
        STORY_UI_DIR,
        script="test:coverage",
        label="story UI coverage",
        missing_label="story UI coverage",
    )


def cmd_info() -> int:
    anki_python = _find_anki_python()
    print(f"Anki Python:  {anki_python}")

    # Python version
    result = subprocess.run(
        [str(anki_python), "--version"],
        capture_output=True, text=True,
    )
    print(f"Python:       {result.stdout.strip()}")

    # Node version (optional)
    node = shutil.which("node")
    if node:
        result = subprocess.run([node, "--version"], capture_output=True, text=True)
        print(f"Node.js:      {result.stdout.strip()}")
    else:
        print("Node.js:      not found")

    npm = shutil.which("npm")
    if npm:
        result = subprocess.run([npm, "--version"], capture_output=True, text=True)
        print(f"npm:          {result.stdout.strip()}")
    else:
        print("npm:          not found")

    print(f"Project root: {ROOT}")
    print(f"Add-on dir:   {ADDON_DIR}")
    return 0


COMMANDS: dict[str, tuple[Callable[[], int], str]] = {
    "setup":       (cmd_setup,       "One-time setup: install dev deps, create symlink, npm install"),
    "test":        (cmd_test,        "Run unit + architecture tests"),
    "test-e2e":    (cmd_test_e2e,    "Run e2e tests (requires Anki runtime)"),
    "lint":        (cmd_lint,        "Run ruff linter"),
    "typecheck":   (cmd_typecheck,   "Run mypy type checker"),
    "arch":        (cmd_arch,        "Run import-linter architecture contracts"),
    "complexity":  (cmd_complexity,  "Run radon complexity check"),
    "deadcode":    (cmd_deadcode,    "Find dead code (vulture)"),
    "security":    (cmd_security,    "Run bandit security linter"),
    "deps":        (cmd_deps,        "Check dependencies (deptry)"),
    "check":       (cmd_check,       "Full QC: config-schema + lint + typecheck + security + deadcode + deps + arch + test + UI coverage + sonar"),
    "coverage":    (cmd_coverage,    "Run tests with coverage report"),
    "sonar":       (cmd_sonar,       "SonarQube analysis (needs SONAR_TOKEN)"),
    "muttest":     (cmd_muttest,     "Mutation testing (slow, opt-in)"),
    "build":       (cmd_build,       "Build all Svelte bundles (settings + story)"),
    "build-ui":    (cmd_build_ui,    "Build Svelte settings bundle"),
    "build-story": (cmd_build_story, "Build Svelte story bundle"),
    "test-svelte": (cmd_test_svelte, "Run settings Svelte UI tests"),
    "test-svelte-coverage": (cmd_test_svelte_coverage, "Run settings Svelte UI tests with coverage"),
    "test-story-svelte": (cmd_test_story_svelte, "Run story Svelte UI tests"),
    "test-story-svelte-coverage": (cmd_test_story_svelte_coverage, "Run story Svelte UI tests with coverage"),
    "config-schema": (cmd_config_schema, "Validate config.json against JSON Schema"),
    "info":        (cmd_info,        "Print discovered paths and versions"),
}


def cmd_help() -> int:
    print("Usage: python3 scripts/dev.py <command>\n")
    print("First time? Run 'setup' to install dev tools (ruff, mypy, radon, etc.):\n")
    print("  python3 scripts/dev.py setup\n")
    print("Commands:")
    max_name = max(len(n) for n in COMMANDS)
    for name, (_, desc) in COMMANDS.items():
        print(f"  {name:<{max_name}}  {desc}")
    print(f"\n  {'help':<{max_name}}  Show this help message")
    return 0


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] in ("help", "--help", "-h"):
        cmd_help()
        raise SystemExit(0)

    command = sys.argv[1]
    if command not in COMMANDS:
        print(f"Unknown command: {command!r}\n")
        cmd_help()
        raise SystemExit(1)

    func, _ = COMMANDS[command]
    print(f"[dev] selected command: {command}")
    raise SystemExit(func())


if __name__ == "__main__":
    main()
