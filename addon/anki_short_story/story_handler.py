"""
Story generation handler — processes the "Generate Story" button click.
"""

import html as html_module
import json
import threading


def wrap_link_handler(original_handler, _links):
    """Wrap the overview link handler to intercept generate_story commands."""
    def wrapped(url: str) -> bool:
        if url == "generate_story":
            handle_generate_story()
            return True  # handled
        return original_handler(url)  # delegate to original
    return wrapped


def handle_generate_story() -> None:
    """Generate a short story from problematic cards using LLM."""
    from aqt import mw
    from .problematic_cards import extract_card_data
    from .prompt import render_prompt
    from .llm import call_llm

    # Show "Generating..." status
    mw.web.eval("document.getElementById('story-status').innerText = 'Generating story...';")

    config = mw.addonManager.getConfig(__name__.split('.')[0])
    llm_config = config.get("llm", {})
    card_sel = config.get("card_selection", {})
    api_key = llm_config.get("api_key", "")

    if not api_key:
        mw.web.eval(
            "document.getElementById('story-status').innerText = "
            "'Error: OpenAI API key not configured. Open Settings to add it.';"
        )
        return

    # Extract card data with filters (always use current deck)
    card_data = extract_card_data(
        mw.col,
        config,
        limit=card_sel.get("limit", 10),
        days_back=card_sel.get("days_back", 0),
        deck_id=mw.col.decks.get_current_id()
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
                    f"window.storyConversation = {messages_json};"
                )
            else:
                mw.web.eval(
                    "document.getElementById('story-status').innerText = "
                    "'Error: Failed to generate story. Check your API key and internet connection.';"
                )

        mw.taskman.run_on_main(_update_ui)

    threading.Thread(target=_do_call, daemon=True).start()
