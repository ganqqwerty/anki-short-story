# WebView & Templates Reference

Reference for Jinja2 templates and JavaScript injection in Anki's webview.
Read this when working on templates, story dialog, congrats page, or JS injection.

---

## Template System

The add-on uses **Jinja2** (bundled with Anki 25.09) for two purposes:

### 1. LLM Prompt Rendering (`prompt.py`)

Renders prompts using Jinja2 template strings from config (user-editable in settings). Templates access `cards` variable with word/definition/sentence/again_count fields. Returns rendered prompt or None if invalid.

### 2. HTML Generation (`templates.py`)

Renders HTML for the story dialog from template files:
- Templates located in `addon/anki_short_story/templates/`
- Organized by purpose:
  - `templates/story/` — story generator UI
  - `templates/components/` — reusable UI elements
- Jinja2 environment with autoescape enabled (prevents XSS)
- Template loading cached (no file I/O after first render)

**Template Files**:
- `story/story_generator.html` - Complete story UI (word tags, generate button, result area, all JS)
- `components/card_tag.html` - Interactive word tag (clickable to open Browser, X to remove)

**Story Generator Architecture**:
The `story_generator.html` template is a self-contained UI component rendered by `story_dialog.py` into a `StoryWebDialog` (non-modal `QDialog` with `AnkiWebView`). The dialog fetches its own cards via `StoryWebDialog.open_if_cards(parent, deck_id)` and is opened from both:
- **Congrats page** (automatically via `congrats_page.py` when review session ends)
- **Reviewer menu** (manually via "Generate Short Story" in the More menu)

Both places are one-liner calls to `StoryWebDialog.open_if_cards()`.

---

## JavaScript in Anki WebView (CRITICAL)

When injecting JavaScript into Anki's webview, there are important gotchas:

### 1. Scripts in innerHTML don't execute

When you inject HTML via `element.innerHTML = ...`, any `<script>` tags are **NOT executed**. This is a browser security feature.

**Wrong approach** (scripts won't run):
```python
overview.mw.web.eval(f"""
    div.innerHTML = {json.dumps(html_with_script_tags)};
""")
```

**Correct approach** - inject JavaScript directly via `web.eval()`:
```python
overview.mw.web.eval(f"""
    div.innerHTML = {json.dumps(html)};
    // JavaScript code here runs immediately
    {javascript_code}
""")
```

### 2. Functions must be on `window` for onclick handlers

Functions defined inside an IIFE (immediately invoked function expression) are not globally accessible. HTML `onclick` handlers need global functions.

**Wrong approach** (functions not accessible):
```python
_JS = """
(function() {
    function myHandler() { ... }  // NOT global!
})();
"""
```

**Correct approach** - attach to `window`:
```python
_JS = """
window.myHandler = function() { ... };  // Globally accessible
"""
```

### 3. JSON in templates needs `|safe` filter

Jinja2's autoescape converts `"` to `&#34;`, breaking JSON parsing.

**Wrong** (JSON gets escaped):
```html
<script type="application/json" id="data">{{ my_json }}</script>
```

**Correct** - use `|safe` filter:
```html
<script type="application/json" id="data">{{ my_json|safe }}</script>
```

The JSON is already safely escaped by Python's `json.dumps()`, so `|safe` is appropriate here.

### 4. Current JavaScript location

Interactive JavaScript is defined in `templates/story/story_generator.html` as inline `<script>` tags. The `StoryWebDialog` loads templates via `AnkiWebView.setHtml()`, which executes scripts normally.
