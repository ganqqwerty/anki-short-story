"""
anki-short-story — Anki add-on.

See DEBUGGING.md at the project root for how to connect this to Anki
and how to attach a debugger.
"""

import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Vendor path setup — must come before any imports that need vendored packages
# ---------------------------------------------------------------------------
_VENDOR = Path(__file__).parent / "vendor"
if str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

# ---------------------------------------------------------------------------
# Optional debugger hook — see DEBUGGING.md for the full workflow.
# Activate by launching Anki with:   DEBUG_ANKI=1 /Applications/Anki.app/Contents/MacOS/launcher
# Then attach in VS Code using the "Attach to Anki" configuration.
# ---------------------------------------------------------------------------
if os.environ.get("DEBUG_ANKI"):
    DEBUGPY_LIB = os.path.expanduser(
        "~/.vscode/extensions/ms-python.debugpy-2025.18.0-darwin-arm64/bundled/libs"
    )
    if DEBUGPY_LIB not in sys.path:
        sys.path.insert(0, DEBUGPY_LIB)
    import debugpy  # noqa: E402

    debugpy.listen(5678)
    print("anki_short_story: debugpy listening on port 5678 — waiting for VS Code to attach...")
    debugpy.wait_for_client()
    print("anki_short_story: debugger attached")

# ---------------------------------------------------------------------------
# Add-on logic
# ---------------------------------------------------------------------------
from aqt import mw, gui_hooks  # noqa: E402

# ---------------------------------------------------------------------------
# Problematic-cards summary — fires once when the review session ends
# ---------------------------------------------------------------------------
import json  # noqa: E402

from .problematic_cards import build_html  # noqa: E402

_shown_this_session = False


def _inject_into_congrats(overview, html: str) -> None:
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


def _inject_story_button(overview) -> None:
    """Inject 'Generate Story' button below the problematic-cards list."""
    overview.mw.web.eval(
        """
        (function() {
            if (document.getElementById('story-button-container')) return;
            var container = document.querySelector('#problematic-cards');
            if (!container) return;

            var div = document.createElement('div');
            div.id = 'story-button-container';
            div.innerHTML = '<button onclick="pycmd(\\'generate_story\\'); return false;" style="margin-top:12px; padding:8px 16px; cursor:pointer;">Generate Story</button><button id="regenerate-button" onclick="pycmd(\\'regenerate_story\\'); return false;" style="margin-left:8px; padding:8px 16px; cursor:pointer; display:none;">Regenerate</button><div id="story-status" style="margin-top:8px;"></div><div id="story-result" style="margin-top:12px; white-space:pre-wrap;"></div>';
            container.appendChild(div);
        })();
        """
    )


def _on_overview_did_refresh(overview) -> None:
    global _shown_this_session
    if overview.mw.col.sched._is_finished():
        if not _shown_this_session:
            _shown_this_session = True
            config = mw.addonManager.getConfig(__name__)

            # Read card selection settings
            card_sel = config.get("card_selection", {})
            html = build_html(
                overview.mw.col,
                config,
                limit=card_sel.get("limit", 10),
                days_back=card_sel.get("days_back", 0),
                deck_id=card_sel.get("deck_id")
            )
            if html:
                _inject_into_congrats(overview, html)
                _inject_story_button(overview)
    else:
        _shown_this_session = False


gui_hooks.overview_did_refresh.append(_on_overview_did_refresh)

# ---------------------------------------------------------------------------
# LLM Story Generation — "Generate Story" button + bridge command
# ---------------------------------------------------------------------------
import html as html_module  # noqa: E402
import threading  # noqa: E402


def _wrap_link_handler(original_handler, _links):
    """Wrap the overview link handler to intercept generate_story commands."""
    def wrapped(url: str) -> bool:
        if url == "generate_story":
            _handle_generate_story()
            return True  # handled
        elif url == "regenerate_story":
            _handle_regenerate_story()
            return True
        elif url.startswith("open_browser:"):
            card_id = int(url.split(":")[1])
            _handle_open_browser(card_id)
            return True
        return original_handler(url)  # delegate to original
    return wrapped


def _handle_generate_story() -> None:
    """Generate a short story from problematic cards using LLM."""
    from .problematic_cards import extract_card_data  # noqa: E402
    from .prompt import render_prompt  # noqa: E402
    from .llm import call_llm  # noqa: E402

    # Show "Generating..." status
    mw.web.eval("document.getElementById('story-status').innerText = 'Generating story...';")

    config = mw.addonManager.getConfig(__name__)
    llm_config = config.get("llm", {})
    card_sel = config.get("card_selection", {})
    api_key = llm_config.get("api_key", "")

    if not api_key:
        mw.web.eval(
            "document.getElementById('story-status').innerText = "
            "'Error: OpenAI API key not configured. Open Settings to add it.';"
        )
        return

    # Extract card data with filters
    card_data = extract_card_data(
        mw.col,
        config,
        limit=card_sel.get("limit", 10),
        days_back=card_sel.get("days_back", 0),
        deck_id=card_sel.get("deck_id")
    )
    if not card_data:
        mw.web.eval(
            "document.getElementById('story-status').innerText = 'No problematic cards found.';"
        )
        return

    # Render prompt
    template = llm_config.get("prompt_template", "")
    prompt = render_prompt(card_data, template)
    if prompt is None:
        mw.web.eval(
            "document.getElementById('story-status').innerText = 'Error: Invalid prompt template.';"
        )
        return

    # Call LLM in background thread
    def _do_call():
        story = call_llm(prompt, llm_config)

        # Update UI on main thread (Qt requirement)
        def _update_ui():
            if story:
                # Store conversation history in JS for future refinements (Feature 7)
                escaped_story = html_module.escape(story)
                messages = [
                    {"role": "user", "content": prompt},
                    {"role": "assistant", "content": story}
                ]
                messages_json = json.dumps(messages)

                mw.web.eval(
                    f"document.getElementById('story-status').innerText = ''; "
                    f"document.getElementById('story-result').innerHTML = {json.dumps(escaped_story)}; "
                    f"window.storyConversation = {messages_json}; "
                    f"document.getElementById('regenerate-button').style.display = 'inline-block';"
                )
            else:
                mw.web.eval(
                    "document.getElementById('story-status').innerText = "
                    "'Error: Failed to generate story. Check your API key and internet connection.';"
                )

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_call, daemon=True).start()


def _handle_regenerate_story() -> None:
    """Clear current story and generate a new one."""
    # Clear the story display
    mw.web.eval(
        "document.getElementById('story-result').innerHTML = ''; "
        "document.getElementById('regenerate-button').style.display = 'none';"
    )
    # Call the normal generation flow
    _handle_generate_story()


def _handle_open_browser(card_id: int) -> None:
    """Open Anki browser with the specified card selected."""
    from aqt import dialogs  # noqa: E402

    try:
        card = mw.col.get_card(card_id)
        dialogs.open("Browser", mw, card=card)
    except Exception:
        # Card may have been deleted since the list was generated
        # Just open browser without selection
        dialogs.open("Browser", mw)


gui_hooks.overview_will_render_bottom.append(_wrap_link_handler)

# ---------------------------------------------------------------------------
# Settings — "Config" button in the add-on manager opens our custom dialog
# ---------------------------------------------------------------------------


def _open_settings():
    from .settings import SettingsDialog  # lazy: settings.py imports Qt widgets

    dlg = SettingsDialog(mw)
    dlg.exec()
    return False  # suppress Anki's default JSON config editor


mw.addonManager.setConfigAction(__name__, _open_settings)

print("anki_short_story: add-on loaded")
