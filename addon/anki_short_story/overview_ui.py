"""
Overview page UI — injects problematic cards list into the congrats screen.
"""

import json
from .problematic_cards import build_html

_shown_this_session = False


def inject_into_congrats(overview, html: str) -> None:
    """Append HTML into the congrats page.

    The congrats page is a SvelteKit app that renders asynchronously after
    the URL loads.  The JS below polls for the .congrats container and
    appends our content once it appears.  json.dumps handles all escaping
    so the HTML is safe to embed in the JS string literal.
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
                }} else if (attempts < 100) {{
                    attempts++;
                    setTimeout(tryInject, 50);
                }}
            }}
            tryInject();
        }})();
        """
    )


def inject_story_button(overview) -> None:
    """Inject 'Generate Story' button below the problematic-cards list."""
    overview.mw.web.eval(
        """
        (function() {
            if (document.getElementById('story-button-container')) return;
            var container = document.querySelector('#problematic-cards');
            if (!container) return;

            var div = document.createElement('div');
            div.id = 'story-button-container';
            div.innerHTML = '<button onclick="pycmd(\\'generate_story\\'); return false;" style="margin-top:12px; padding:8px 16px; cursor:pointer;">Generate Story</button><div id="story-status" style="margin-top:8px;"></div><div id="story-result" style="margin-top:12px; white-space:pre-wrap;"></div>';
            container.appendChild(div);
        })();
        """
    )


def on_overview_did_refresh(overview) -> None:
    """Hook callback: show problematic cards when review session ends."""
    global _shown_this_session

    if overview.mw.col.sched._is_finished():
        if not _shown_this_session:
            _shown_this_session = True

            from aqt import mw
            config = mw.addonManager.getConfig(__name__.split('.')[0])

            # Read card selection settings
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
                inject_story_button(overview)
    else:
        _shown_this_session = False
