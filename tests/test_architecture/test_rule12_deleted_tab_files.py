"""Rule 12 — deleted tab files must not exist.

As each tab is migrated to Svelte, the corresponding Python tab file is
deleted. This test enforces that deleted files stay deleted.

Update DELETED_FILES when completing each migration phase:
  Phase 1: add "settings/prompt_tab.py"
  Phase 2: add "settings/ai_tab.py"
  Phase 3: add "settings/fields_tab.py", "settings/fields_autodetect.py",
            "settings/autodetect_dialog.py"
  Phase 4: add "settings/tts_tab.py"
  Phase 5: add "settings/params_tab.py"
  Phase 6: add "settings/tweaks_tab.py"
"""

import pytest

from .conftest import ADDON_DIR

# Relative paths (from ADDON_DIR) of files that must no longer exist.
# Grows with each completed migration phase.
DELETED_FILES: list[str] = [
    # Phase 1: prompt tab migrated to Svelte
    "settings/prompt_tab.py",
    # Phase 2: AI tab migrated to Svelte
    "settings/ai_tab.py",
    # Phase 3: fields tabs migrated to Svelte
    "settings/fields_tab.py",
    "settings/fields_autodetect.py",
    "settings/autodetect_dialog.py",
    # Phase 4: TTS tab migrated to Svelte
    "settings/tts_tab.py",
    # Phase 5: Params tab migrated to Svelte
    "settings/params_tab.py",
    # Phase 6: Tweaks tab migrated to Svelte
    "settings/tweaks_tab.py",
]


@pytest.mark.parametrize("rel_path", DELETED_FILES if DELETED_FILES else ["_sentinel"])
def test_deleted_files_do_not_exist(rel_path: str) -> None:
    """Each file in DELETED_FILES must not exist in the addon directory."""
    if rel_path == "_sentinel":
        # No files to check in Phase 0 — test always passes
        return
    file_path = ADDON_DIR / rel_path
    assert not file_path.exists(), (
        f"File '{rel_path}' should have been deleted as part of the Svelte migration "
        f"but still exists at: {file_path}"
    )
