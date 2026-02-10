"""Architecture Rule 10: Database access restricted to PURE layer.

Only PURE layer modules can access Anki's database (col.db, col.models, etc.).
UI, SETTINGS, BRIDGE, and ENTRY_POINT layers must call PURE layer functions.

Private Anki APIs (methods starting with _) are forbidden everywhere except
db_helpers.py which wraps them for internal use.
"""

import re
from pathlib import Path

from .conftest import (
    ADDON_DIR,
    BRIDGE_MODULES,
    ENTRY_POINT,
    PURE_MODULES,
    SETTINGS_TAB_MODULES,
    UI_MODULES,
    _module_files,
)

# Layers that CANNOT access database directly
FORBIDDEN_LAYERS = UI_MODULES | SETTINGS_TAB_MODULES | BRIDGE_MODULES | ENTRY_POINT

# Database access patterns to detect
DB_ACCESS_PATTERNS = [
    r"col\.db\.",           # Raw SQL: col.db.all(), col.db.execute()
    r"col\.get_card",       # Card retrieval
    r"col\.get_note",       # Note retrieval
    r"col\.models\.",       # Model metadata
    r"col\.decks\.",        # Deck metadata
    r"col\.sched\.",        # Scheduler access
    r"mw\.col\.db\.",       # Raw SQL via mw
    r"mw\.col\.get_card",   # Card retrieval via mw
    r"mw\.col\.get_note",   # Note retrieval via mw
    r"mw\.col\.models\.",   # Model metadata via mw
    r"mw\.col\.decks\.",    # Deck metadata via mw
    r"mw\.col\.sched\.",    # Scheduler access via mw
]

# Private API pattern (methods starting with _)
PRIVATE_API_PATTERN = r"(col|mw\.col)\.[a-z_]+\._[a-z_]+"

# Modules allowed to use private APIs (only db_helpers)
PRIVATE_API_ALLOWED = {"db_helpers"}


def _find_db_access(file_path: Path) -> list[tuple[int, str, str]]:
    """Find database access patterns in a Python file.

    Returns:
        List of (line_number, pattern, line_text) tuples
    """
    violations = []
    content = file_path.read_text()

    for line_num, line in enumerate(content.splitlines(), start=1):
        # Skip comments
        if line.strip().startswith("#"):
            continue

        # Check each pattern
        for pattern in DB_ACCESS_PATTERNS:
            if re.search(pattern, line):
                violations.append((line_num, pattern, line.strip()))

    return violations


def _find_private_api_usage(file_path: Path, module_name: str) -> list[tuple[int, str]]:
    """Find private API usage (methods starting with _).

    Args:
        file_path: Path to Python file
        module_name: Module name for exemption check

    Returns:
        List of (line_number, line_text) tuples
    """
    if module_name in PRIVATE_API_ALLOWED:
        return []

    violations = []
    content = file_path.read_text()

    for line_num, line in enumerate(content.splitlines(), start=1):
        # Skip comments
        if line.strip().startswith("#"):
            continue

        # Check for private API usage
        if re.search(PRIVATE_API_PATTERN, line):
            violations.append((line_num, line.strip()))

    return violations


def test_ui_settings_no_db_access():
    """UI, SETTINGS, BRIDGE, and ENTRY_POINT layers cannot access database directly."""
    violations = []

    for module_name in FORBIDDEN_LAYERS:
        for file_path in _module_files(module_name):
            db_violations = _find_db_access(file_path)
            if db_violations:
                for line_num, pattern, line_text in db_violations:
                    violations.append(
                        f"{file_path.relative_to(ADDON_DIR)}:{line_num} - "
                        f"Forbidden DB access (pattern: {pattern})\n"
                        f"  {line_text}\n"
                    )

    assert not violations, (
        f"Found {len(violations)} database access violations in non-PURE layers:\n\n"
        + "\n".join(violations)
        + "\n\nOnly PURE layer modules can access col.db, col.models, col.decks, etc.\n"
        "Use db_helpers.py functions instead (get_all_models, get_all_decks, etc.)."
    )


def test_no_private_api_usage():
    """Private Anki APIs (methods starting with _) are forbidden except in db_helpers."""
    violations = []

    # Check all layers
    all_modules = PURE_MODULES | FORBIDDEN_LAYERS | BRIDGE_MODULES
    for module_name in all_modules:
        for file_path in _module_files(module_name):
            private_violations = _find_private_api_usage(file_path, module_name)
            if private_violations:
                for line_num, line_text in private_violations:
                    violations.append(
                        f"{file_path.relative_to(ADDON_DIR)}:{line_num} - "
                        f"Forbidden private API usage\n"
                        f"  {line_text}\n"
                    )

    assert not violations, (
        f"Found {len(violations)} private API usage violations:\n\n"
        + "\n".join(violations)
        + "\n\nPrivate APIs (methods starting with _) should only be used in db_helpers.py.\n"
        "Wrap private APIs in public helper functions instead."
    )


def test_pure_layer_can_access_db():
    """Verify PURE layer modules CAN access database (sanity check)."""
    # This test documents that PURE layer is allowed to access database
    # It doesn't enforce anything, just checks that the patterns exist

    pure_db_access = 0
    for module_name in PURE_MODULES:
        for file_path in _module_files(module_name):
            violations = _find_db_access(file_path)
            pure_db_access += len(violations)

    # We expect at least some database access in PURE layer
    assert pure_db_access > 0, (
        "Expected to find database access in PURE layer modules. "
        "If this fails, the regex patterns may be broken."
    )
