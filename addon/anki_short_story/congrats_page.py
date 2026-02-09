"""Congrats page UI — injects problematic cards and story generator into the congrats screen.

This module handles:
- DOM injection into Anki's congrats page (SvelteKit app)
- Bridge command routing (delegated to bridge_handler)
- Building HTML for the congrats page (build_html)

The core story generation logic is in story_service.py.
Bridge command handling is in bridge_handler.py.
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING

from .templates import render_template, safe_json_for_html

if TYPE_CHECKING:
    from anki.collection import Collection

logger = logging.getLogger(__name__)

_shown_this_session = False


def build_html(
    col: Collection,
    config: dict | None,
    deck_id: int | None = None,
) -> str | None:
    """Build the HTML snippet for problematic cards, or None if there are none.

    Args:
        col: Anki collection
        config: Config dict with field mappings
        deck_id: Filter to specific deck (None = all decks)

    Returns:
        HTML string or None if there are no problematic cards.
        If problematic cards exist but note types aren't mapped, returns an instruction message.
    """
    from .card_strategies import PERIOD_MAP, has_cards_by_strategy, is_fsrs_enabled
    from .story_service import get_cards_for_story_with_strategy

    card_sel = (config or {}).get("card_selection", {})
    strategy = card_sel.get("strategy", "most_fails")
    period = card_sel.get("period", "today")
    suspended = card_sel.get("suspended", "exclude")
    days_back = PERIOD_MAP.get(period, 0)

    logger.debug("build_html: strategy=%s period=%s suspended=%s deck_id=%s",
                 strategy, period, suspended, deck_id)

    # Lightweight check: any reviewed cards at all?
    if not has_cards_by_strategy(col, days_back, suspended, deck_id):
        logger.debug("build_html: no reviewed cards")
        return None

    # Get card data filtered by field mappings
    card_data = get_cards_for_story_with_strategy(
        col, config or {},
        strategy=strategy, period=period, suspended=suspended,
        deck_id=deck_id,
    )

    # Read tweak buttons from config
    tweaks = (config or {}).get("tweaks", [])
    tweaks_json = safe_json_for_html(tweaks)

    # Check if TTS is configured (provider selected + API key present)
    tts_config = (config or {}).get("tts", {})
    tts_provider = tts_config.get("provider", "")
    tts_has_key = bool(tts_config.get(tts_provider, {}).get("api_key", "")) if tts_provider else False
    tts_configured = "true" if (tts_provider and tts_has_key) else "false"

    fsrs_enabled = is_fsrs_enabled(col, deck_id)

    # Prepare context for template
    context = {
        "show_instruction": len(card_data) == 0,
        "cards": card_data,
        "cards_json": safe_json_for_html(card_data),
        "tweaks": tweaks,
        "tweaks_json": tweaks_json,
        "tts_configured": tts_configured,
        "fsrs_enabled": fsrs_enabled,
        "selected_strategy": card_sel.get("strategy", "most_fails"),
        "selected_period": card_sel.get("period", "today"),
        "selected_suspended": card_sel.get("suspended", "exclude"),
    }

    html = render_template("congrats/problematic_cards.html", **context)
    logger.debug("build_html: rendered HTML length=%d", len(html) if html else 0)
    return html


def inject_into_congrats(overview, html: str) -> None:
    """Append HTML into the congrats page.

    The congrats page is a SvelteKit app that renders asynchronously after
    the URL loads.  The JS below polls for the .congrats container and
    appends our content once it appears.  json.dumps handles all escaping
    so the HTML is safe to embed in the JS string literal.

    Note: Scripts in innerHTML don't execute automatically, so after injection
    we find any <script> tags and eval() their content manually.
    """
    logger.debug("inject_into_congrats: injecting HTML")
    overview.mw.web.eval(
        f"""
        (function() {{
            if (document.getElementById('problematic-cards')) return;
            var attempts = 0;
            function tryInject() {{
                var container = document.querySelector('.congrats');
                if (container) {{
                    var div = document.createElement('div');
                    div.id = 'problematic-cards';
                    div.innerHTML = {json.dumps(html)};
                    container.appendChild(div);

                    // Execute scripts (innerHTML doesn't run them automatically)
                    var scripts = div.querySelectorAll('script');
                    scripts.forEach(function(script) {{
                        if (script.type === '' || script.type === 'text/javascript') {{
                            eval(script.textContent);
                        }}
                    }});
                }} else if (attempts < 100) {{
                    attempts++;
                    setTimeout(tryInject, 50);
                }}
            }}
            tryInject();
        }})();
        """
    )


def on_overview_did_refresh(overview) -> None:
    """Hook callback: show problematic cards when review session ends."""
    global _shown_this_session

    is_finished = overview.mw.col.sched._is_finished()
    logger.debug("on_overview_did_refresh: is_finished=%s", is_finished)
    if is_finished:
        if not _shown_this_session:
            _shown_this_session = True

            from aqt import mw
            config = mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__)) or {}

            html = build_html(
                overview.mw.col,
                config,
                deck_id=overview.mw.col.decks.get_current_id(),
            )
            if html:
                inject_into_congrats(overview, html)
                _setup_bridge_handler(overview)
    else:
        _shown_this_session = False


def _setup_bridge_handler(overview) -> None:
    """Wrap the overview's link handler to intercept our commands."""
    from .bridge_handler import dispatch_bridge_command

    logger.debug("_setup_bridge_handler: deck_id=%s", overview.mw.col.decks.get_current_id())
    original_handler = overview._linkHandler
    deck_id = overview.mw.col.decks.get_current_id()

    def wrapped_handler(url: str) -> bool:
        if dispatch_bridge_command(url, overview.mw.web.eval, deck_id=deck_id):
            return True
        result: bool = original_handler(url)
        return result

    overview._linkHandler = wrapped_handler
    overview.web.set_bridge_command(wrapped_handler, overview)
