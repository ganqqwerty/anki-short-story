"""
Overview page UI — injects problematic cards list into the congrats screen.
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
                _setup_bridge_handler(overview)
    else:
        _shown_this_session = False


def _setup_bridge_handler(overview) -> None:
    """Wrap the overview's link handler to intercept our commands."""
    from .story_handler import handle_generate_story

    # Save the original handler
    original_handler = overview._linkHandler

    # Create wrapped handler
    def wrapped_handler(url: str) -> bool:
        # Handle generate_story with card IDs
        if url.startswith("generate_story:"):
            card_ids_json = url[len("generate_story:"):]
            print(f"[AnkiStory] Bridge received generate_story, raw JSON: {card_ids_json}")
            try:
                card_ids = json.loads(card_ids_json)
                print(f"[AnkiStory] Parsed card_ids: {card_ids}, types: {[type(x) for x in card_ids]}")
            except json.JSONDecodeError as e:
                print(f"[AnkiStory] JSON decode error: {e}")
                card_ids = None
            handle_generate_story(card_ids)
            return True

        # Handle open browser
        if url.startswith("open_browser:"):
            try:
                card_id = int(url[len("open_browser:"):])
                _open_browser_for_card(card_id)
            except ValueError:
                pass
            return True

        return original_handler(url)

    # Replace the handler
    overview._linkHandler = wrapped_handler
    overview.web.set_bridge_command(wrapped_handler, overview)


def _open_browser_for_card(card_id: int) -> None:
    """Open browser filtered to specific card."""
    from aqt import mw
    from aqt.browser import Browser

    browser = Browser(mw, search=(f"cid:{card_id}",))
    browser.show()
