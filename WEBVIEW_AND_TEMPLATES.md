# WebView & Templates Reference

Reference for Jinja2 templates and JavaScript injection in Anki's webview.
Read this when working on templates, story dialog, congrats page, or JS injection.

---

## Template System

The add-on uses **Jinja2** (bundled with Anki 25.09) for two purposes:

### 1. LLM Prompt Rendering (`prompt.py`)

Renders prompts using Jinja2 template strings from config (user-editable in settings). Templates access `cards` variable with word/definition/sentence/again_count fields. Returns rendered prompt or None if invalid.

### 2. Story Dialog UI (Svelte)

The story dialog UI is a **Svelte 5 application** compiled to a single JS+CSS bundle:
- Source: `story_ui/src/` (TypeScript + Svelte components)
- Build output: `addon/anki_short_story/templates/story_svelte/story_bundle.{js,css}`
- Rebuild after changes: `python3 scripts/dev.py build-story`
- Bundle files are committed to git (users without Node.js can still install)

**Story Generator Architecture**:
`story_dialog.py._render_story_html()` builds an HTML shell that:
1. Injects `window.__INITIAL_STATE__` (JSON built by `story_initial_state.py`)
2. Inlines the compiled `story_bundle.js` and `story_bundle.css`
3. Mounts the Svelte app on `<div id="app">`

The `StoryWebDialog` (non-modal `QDialog` with `AnkiWebView`) is opened from both:
- **Congrats page** (automatically via `congrats_page.py` when review session ends)
- **Reviewer menu** (manually via "Generate Short Story" in the More menu)

Both places are one-liner calls to `StoryWebDialog.open_if_cards()`.

All communication between Svelte and Python goes through `bridge.ts` → `pycmd()` → `story_dialog_commands.py`. Async operations (generate, tweak, refresh, TTS) use the `async_cmd:` dispatch pattern.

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

**Story dialog**: JavaScript lives in `story_ui/src/` as Svelte 5 + TypeScript components, compiled to `story_bundle.js`. The `StoryWebDialog` inlines the bundle into the webview HTML.

**Settings dialog**: JavaScript lives in `settings_ui/src/` as Svelte 5 + TypeScript, compiled to `settings_bundle.js`. Same inline approach.
