#!/usr/bin/env python3
"""Build a validated .ankiaddon package for distribution.

Usage:
    python scripts/release.py              # build (runs checks first)
    python scripts/release.py --skip-checks  # skip pytest/ruff/mypy
    python scripts/release.py --version 0.2.0  # override version

The output is ``dist/anki-short-story-<version>.ankiaddon`` — a ZIP archive
whose root contains the add-on files (no enclosing folder).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON_DIR = ROOT / "addon" / "anki_short_story"
DIST_DIR = ROOT / "dist"
ADDON_PACKAGE = "1000000001"
ADDON_DISPLAY_NAME = "Anki Short Story"
ADDON_HOMEPAGE = "https://github.com/ganqqwerty/anki-short-story"
MANIFEST_NAME = "manifest.json"

# File extensions to include (outside vendor/)
INCLUDE_EXTENSIONS = {".py", ".html", ".json", ".pyi", ".typed", ".js", ".css"}

# Patterns to always exclude
EXCLUDE_PATTERNS = {
    "meta.json",
    "__pycache__",
    ".pyc",
    ".so",
    ".pyd",
    ".c",
}

# Import Anki Python discovery from dev.py (sibling script)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dev import _find_anki_python  # noqa: E402


def _read_pyproject_version() -> str:
    """Read version from pyproject.toml."""
    pyproject = ROOT / "pyproject.toml"
    text = pyproject.read_text()
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        print("ERROR: Could not find version in pyproject.toml")
        sys.exit(1)
    return match.group(1)


def _read_init_version() -> str:
    """Read __version__ from _version.py."""
    version_file = ADDON_DIR / "_version.py"
    text = version_file.read_text()
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        print("ERROR: Could not find __version__ in _version.py")
        sys.exit(1)
    return match.group(1)


def _verify_versions(version: str) -> None:
    """Verify pyproject.toml and __init__.py versions match."""
    pyproject_ver = _read_pyproject_version()
    init_ver = _read_init_version()

    errors = []
    if pyproject_ver != version:
        errors.append(f"pyproject.toml has {pyproject_ver!r}, expected {version!r}")
    if init_ver != version:
        errors.append(f"__init__.py has {init_ver!r}, expected {version!r}")
    if pyproject_ver != init_ver:
        errors.append(
            f"Version mismatch: pyproject.toml={pyproject_ver!r} vs __init__.py={init_ver!r}"
        )

    if errors:
        for e in errors:
            print(f"ERROR: {e}")
        sys.exit(1)
    print(f"  Version: {version}")


def _run_checks() -> None:
    """Run pytest, ruff, and mypy using Anki's bundled Python."""
    anki_python = str(_find_anki_python())
    checks = [
        ([anki_python, "-m", "pytest", "tests/"], "pytest"),
        ([anki_python, "-m", "ruff", "check"], "ruff"),
        ([anki_python, "-m", "mypy"], "mypy"),
    ]
    for cmd, name in checks:
        print(f"  Running {name}...")
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"FAILED: {name}")
            print(result.stdout)
            print(result.stderr)
            sys.exit(1)
    print("  All checks passed.")


def _should_include(path: Path) -> bool:
    """Decide whether a file should be included in the archive."""
    name = path.name
    # Exclude meta.json
    if name == "meta.json":
        return False
    # Exclude __pycache__ dirs and .pyc files
    if "__pycache__" in path.parts:
        return False
    if path.suffix in {".pyc", ".so", ".pyd", ".c"}:
        return False

    # In vendor/, include everything that passes the exclusion filters
    rel = path.relative_to(ADDON_DIR)
    if rel.parts and rel.parts[0] == "vendor":
        return True

    # Outside vendor/, include only specific extensions
    return path.suffix in INCLUDE_EXTENSIONS


def _build_manifest(version: str) -> dict[str, str]:
    """Build the install manifest required by Anki's add-on installer."""
    return {
        "package": ADDON_PACKAGE,
        "name": ADDON_DISPLAY_NAME,
        "human_version": version,
        "homepage": ADDON_HOMEPAGE,
    }


def _build_archive(version: str) -> Path:
    """Build the .ankiaddon ZIP archive."""
    DIST_DIR.mkdir(exist_ok=True)
    output = DIST_DIR / f"anki-short-story-{version}.ankiaddon"

    files_added = 0
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
        manifest_json = json.dumps(_build_manifest(version), indent=2, sort_keys=True)
        zf.writestr(MANIFEST_NAME, f"{manifest_json}\n")
        files_added += 1

        for path in sorted(ADDON_DIR.rglob("*")):
            if not path.is_file():
                continue
            if not _should_include(path):
                continue
            arcname = str(path.relative_to(ADDON_DIR))
            if arcname == MANIFEST_NAME:
                continue
            zf.write(path, arcname)
            files_added += 1

    print(f"  Archive: {output}")
    print(f"  Files:   {files_added}")
    return output


def _validate_archive(archive: Path) -> None:
    """Validate the built archive."""
    with zipfile.ZipFile(archive, "r") as zf:
        names = zf.namelist()
        manifest_data = _read_archive_manifest(zf, names)

    errors = []

    if len(names) != len(set(names)):
        errors.append("Duplicate file paths found in archive")

    # meta.json must not be in the archive
    if "meta.json" in names:
        errors.append("meta.json found in archive (contains user secrets)")

    # Required files must be present
    required = [MANIFEST_NAME, "__init__.py", "config.json"]
    for req in required:
        if req not in names:
            errors.append(f"Required file missing: {req}")

    if manifest_data is None:
        errors.append("manifest.json is missing or invalid JSON")
    else:
        _validate_manifest_data(manifest_data, errors)

    # No cache/binary files
    for name in names:
        if "__pycache__" in name or name.endswith((".pyc", ".so", ".pyd")):
            errors.append(f"Unexpected file in archive: {name}")

    if errors:
        for e in errors:
            print(f"VALIDATION ERROR: {e}")
        sys.exit(1)
    print("  Validation passed.")


def _read_archive_manifest(
    zf: zipfile.ZipFile, names: list[str]
) -> dict[str, object] | None:
    if MANIFEST_NAME not in names:
        return None
    try:
        data = json.loads(zf.read(MANIFEST_NAME).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def _validate_manifest_data(manifest: dict[str, object], errors: list[str]) -> None:
    package = manifest.get("package")
    name = manifest.get("name")
    if not isinstance(package, str) or not package:
        errors.append("manifest.json must include a non-empty package string")
    if package != ADDON_PACKAGE:
        errors.append(f"manifest.json package must be {ADDON_PACKAGE!r}")
    if not isinstance(name, str) or not name:
        errors.append("manifest.json must include a non-empty name string")


_BUNDLE_CHECKS = [
    ("settings_ui/src", ADDON_DIR / "templates" / "settings" / "settings_bundle.js"),
    ("story_ui/src", ADDON_DIR / "templates" / "story_svelte" / "story_bundle.js"),
]


def _verify_bundles_fresh() -> None:
    """Check that Svelte bundle files exist and are newer than their sources."""
    for src_rel, bundle_path in _BUNDLE_CHECKS:
        src_dir = ROOT / src_rel
        if not src_dir.is_dir():
            continue  # Source dir missing — skip (not all devs have both UIs)

        if not bundle_path.exists():
            print(f"ERROR: Bundle missing: {bundle_path.relative_to(ROOT)}")
            print("  Run: python3 scripts/dev.py build")
            sys.exit(1)

        bundle_mtime = bundle_path.stat().st_mtime
        newest_source = max(
            (f.stat().st_mtime for f in src_dir.rglob("*") if f.suffix in {".svelte", ".ts"}),
            default=0.0,
        )

        if newest_source > bundle_mtime:
            print(f"ERROR: Bundle is stale: {bundle_path.relative_to(ROOT)}")
            print(f"  Source in {src_rel}/ is newer than the compiled bundle.")
            print("  Run: python3 scripts/dev.py build")
            sys.exit(1)

    print("  Svelte bundles are up to date.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build .ankiaddon package")
    parser.add_argument("--version", help="Override version (default: read from pyproject.toml)")
    parser.add_argument("--skip-checks", action="store_true", help="Skip pytest/ruff/mypy")
    args = parser.parse_args()

    version = args.version or _read_pyproject_version()

    print("Building .ankiaddon package...")
    _verify_versions(version)

    if not args.skip_checks:
        _run_checks()
        _verify_bundles_fresh()
    else:
        print("  Skipping checks.")

    archive = _build_archive(version)
    _validate_archive(archive)
    print(f"Done: {archive}")


if __name__ == "__main__":
    main()
