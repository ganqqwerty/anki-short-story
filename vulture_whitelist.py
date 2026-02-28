# vulture_whitelist.py — suppress known false positives for vulture dead code detection.
#
# Vulture scans addon/anki_short_story/ and flags functions/variables that
# appear unused within that scope. These entries mark legitimate uses that
# vulture's static analysis cannot detect (hook registration, pytest fixtures,
# dynamic dispatch, re-exports).

# Hook callbacks (registered via gui_hooks.*.append in __init__.py)
on_overview_did_refresh  # noqa: registered in __init__.py
on_overview_will_render_bottom  # noqa: registered in __init__.py
_migrate_config  # noqa: main_window_did_init callback
_setup_file_logging  # noqa: main_window_did_init callback
_apply_log_level  # noqa: main_window_did_init callback
_setup_menu  # noqa: main_window_did_init callback
_cleanup_tts_temp  # noqa: main_window_did_init callback
_open_settings  # noqa: mw.addonManager.setConfigAction callback

# Module setup functions (called from __init__.py via lazy imports)
setup_reviewer_menu  # noqa: called from __init__.py
setup_deck_browser_menu  # noqa: called from __init__.py

# TYPE_CHECKING imports (used only for type annotations, not at runtime)
CardId  # noqa: TYPE_CHECKING import in card_strategies.py, problematic_cards.py
DeckId  # noqa: TYPE_CHECKING import in card_strategies.py, db_helpers.py
NotetypeId  # noqa: TYPE_CHECKING import in db_helpers.py, auto_mapping/mapper.py
NoteId  # noqa: TYPE_CHECKING import in auto_mapping/sampler.py

# Re-exports
__version__  # noqa: re-exported by __init__.py
