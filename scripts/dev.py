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
import shutil
import subprocess
import sys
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


def _run(cmd: list[str], env: dict[str, str] | None = None, cwd: Path | None = None) -> int:
    """Run a command, inheriting stdio. Returns the exit code."""
    merged_env = None
    if env:
        merged_env = {**os.environ, **env}
    result = subprocess.run(cmd, cwd=cwd or ROOT, env=merged_env)
    return result.returncode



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
    rc = _run([str(anki_python), "-m", "pip", "install", "--quiet"] + DEV_DEPS)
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
            rc = _run(["npm", "install", "--legacy-peer-deps"], cwd=ui_dir)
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
    anki_python = _find_anki_python()
    return _run([str(anki_python), "-m", "pytest", "tests/", "-v"])


def cmd_test_e2e() -> int:
    anki_python = _find_anki_python()
    return _run([str(anki_python), "-m", "pytest", "e2e/", "-v"])


def cmd_lint() -> int:
    anki_python = _find_anki_python()
    return _run([str(anki_python), "-m", "ruff", "check"])


def cmd_typecheck() -> int:
    anki_python = _find_anki_python()
    return _run([str(anki_python), "-m", "mypy"])


def cmd_arch() -> int:
    anki_python = _find_anki_python()
    bin_dir = _anki_bin_dir(anki_python)
    lint_imports = bin_dir / "lint-imports"
    if not lint_imports.is_file():
        _die(f"lint-imports not found at {lint_imports}. Run: python3 scripts/dev.py setup")
    return _run([str(lint_imports)], env={"PYTHONPATH": "addon"})


def cmd_complexity() -> int:
    anki_python = _find_anki_python()
    return _run([
        str(anki_python), "-m", "radon", "cc",
        "addon/anki_short_story/",
        "--min", "C",
        "--ignore", "vendor",
        "--show-complexity",
    ])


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
    ])


def cmd_security() -> int:
    """Run bandit security linter."""
    anki_python = _find_anki_python()
    return _run([
        str(anki_python), "-m", "bandit",
        "-r", "addon/anki_short_story/",
        "--exclude", "addon/anki_short_story/vendor",
        "-c", "pyproject.toml",
    ])


def cmd_deps() -> int:
    """Check for unused/missing dependencies."""
    anki_python = _find_anki_python()
    return _run([str(anki_python), "-m", "deptry", "."])


def cmd_muttest() -> int:
    """Run mutation testing (slow, opt-in). Pass extra args after --."""
    anki_python = _find_anki_python()
    extra = sys.argv[2:]
    return _run([str(anki_python), "-m", "mutmut", "run"] + extra)


def cmd_coverage() -> int:
    anki_python = _find_anki_python()
    return _run([
        str(anki_python), "-m", "pytest", "tests/",
        "--cov", "--cov-report=term-missing",
    ])


def cmd_sonar() -> int:
    """Generate coverage XML and run sonar-scanner."""
    anki_python = _find_anki_python()
    scanner_path = shutil.which("sonar-scanner")
    if not scanner_path:
        _die("sonar-scanner not found. Install: brew install sonar-scanner")
    scanner: str = scanner_path
    dotenv = _load_dotenv()
    token = os.environ.get("SONAR_TOKEN") or dotenv.get("SONAR_TOKEN")
    if not token:
        _die("SONAR_TOKEN not set. Add it to .env or export it. Generate at http://localhost:9000.")
    # Generate coverage XML (proceed to scanner even if some tests fail)
    coverage_xml = ROOT / "coverage.xml"
    _run([
        str(anki_python), "-m", "pytest", "tests/",
        "--cov", "--cov-report=xml", "-q",
    ])
    if not coverage_xml.is_file():
        print("WARNING: coverage.xml not generated, sonar will run without coverage data.")
    return _run([scanner], env={"SONAR_TOKEN": token})


def cmd_check() -> int:
    """Full QC: config-schema + lint + typecheck + security + deadcode + deps + arch + test + svelte + sonar.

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
        ("test-svelte", cmd_test_svelte),
        ("test-story-svelte", cmd_test_story_svelte),
        ("sonar", cmd_sonar),
    ]
    failed: list[str] = []
    for name, func in steps:
        print(f"\n{'='*60}")
        print(f"  {name}")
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
    )


def cmd_build_ui() -> int:
    if not SETTINGS_UI_DIR.is_dir():
        _die("settings_ui/ directory not found.")
    if not shutil.which("npm"):
        _die("npm not found. Install Node.js 18+.")
    return _run(["npm", "run", "build"], cwd=SETTINGS_UI_DIR)


def cmd_build_story() -> int:
    if not STORY_UI_DIR.is_dir():
        _die("story_ui/ directory not found.")
    if not shutil.which("npm"):
        _die("npm not found. Install Node.js 18+.")
    return _run(["npm", "run", "build"], cwd=STORY_UI_DIR)


def cmd_build() -> int:
    rc = cmd_build_ui()
    if rc != 0:
        return rc
    return cmd_build_story()


def cmd_test_svelte() -> int:
    if not SETTINGS_UI_DIR.is_dir():
        print("settings_ui/ not found — skipping Svelte tests.")
        return 0
    node_modules = SETTINGS_UI_DIR / "node_modules"
    if not node_modules.is_dir():
        print("settings_ui/node_modules not found — skipping Svelte tests.")
        print("  Run: python3 scripts/dev.py setup")
        return 0
    return _run(["npm", "test"], cwd=SETTINGS_UI_DIR)


def cmd_test_story_svelte() -> int:
    if not STORY_UI_DIR.is_dir():
        print("story_ui/ not found — skipping story Svelte tests.")
        return 0
    node_modules = STORY_UI_DIR / "node_modules"
    if not node_modules.is_dir():
        print("story_ui/node_modules not found — skipping story Svelte tests.")
        print("  Run: python3 scripts/dev.py setup")
        return 0
    return _run(["npm", "test"], cwd=STORY_UI_DIR)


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
    "check":       (cmd_check,       "Full QC: config-schema + lint + typecheck + security + deadcode + deps + arch + test + svelte + sonar"),
    "coverage":    (cmd_coverage,    "Run tests with coverage report"),
    "sonar":       (cmd_sonar,       "SonarQube analysis (needs SONAR_TOKEN)"),
    "muttest":     (cmd_muttest,     "Mutation testing (slow, opt-in)"),
    "build":       (cmd_build,       "Build all Svelte bundles (settings + story)"),
    "build-ui":    (cmd_build_ui,    "Build Svelte settings bundle"),
    "build-story": (cmd_build_story, "Build Svelte story bundle"),
    "test-svelte": (cmd_test_svelte, "Run settings Svelte UI tests"),
    "test-story-svelte": (cmd_test_story_svelte, "Run story Svelte UI tests"),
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
    raise SystemExit(func())


if __name__ == "__main__":
    main()
