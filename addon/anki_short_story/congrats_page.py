"""Congrats page UI — injects problematic cards and story generator into the congrats screen.

This module handles:
- DOM injection into Anki's congrats page (SvelteKit app)
- Bridge command routing (delegated to bridge_handler)

The core story generation logic is in story_service.py.
Bridge command handling is in bridge_handler.py.
"""

import json
import logging

from .problematic_cards import build_html

logger = logging.getLogger(__name__)

_shown_this_session = False


def inject_into_congrats(overview, html: str) -> None:
    """Append HTML into the congrats page.

    The congrats page is a SvelteKit app that renders asynchronously after
    the URL loads.  The JS below polls for the .congrats container and
    appends our content once it appears.  json.dumps handles all escaping
    so the HTML is safe to embed in the JS string literal.

    Note: Scripts in innerHTML don't execute automatically, so after injection
    we find any <script> tags and eval() their content manually.
    """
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

    if overview.mw.col.sched._is_finished():
        if not _shown_this_session:
            _shown_this_session = True

            from .bridge_handler import get_config
            config = get_config()

            card_sel = config.get("card_selection", {})
            html = build_html(
                overview.mw.col,
                config,
                limit=card_sel.get("limit", 10),
                days_back=card_sel.get("days_back", 0),
                deck_id=overview.mw.col.decks.get_current_id()
            )
            if html:
                inject_into_congrats(overview, html)
                _setup_bridge_handler(overview)
    else:
        _shown_this_session = False


def _setup_bridge_handler(overview) -> None:
    """Wrap the overview's link handler to intercept our commands."""
    from .bridge_handler import dispatch_bridge_command

    original_handler = overview._linkHandler
    deck_id = overview.mw.col.decks.get_current_id()

    def wrapped_handler(url: str) -> bool:
        if dispatch_bridge_command(url, overview.mw.web.eval, deck_id=deck_id):
            return True
        result: bool = original_handler(url)
        return result

    overview._linkHandler = wrapped_handler
    overview.web.set_bridge_command(wrapped_handler, overview)
