# WebView & Templates Reference

Read this when working on prompt templates, the story dialog, the settings dialog, or any JavaScript injected into Anki webviews.

## There are three different "template" systems

### 1. Prompt templates

User-editable prompt text lives in config under `llm.prompt_template`.

Current architecture:

- Jinja2 rendering still exists, but prompt assembly is now owned by `prompt_pipeline.core`
- prompt templates are instruction-only; they do not directly iterate over `cards`
- the XML card block is built separately in `prompt_pipeline/xml_cards.py`
- prompt variables and language fields are merged into the final prompt by backend code
- annotated mode appends its required structured-output suffix in `prompt_pipeline.annotated_mode`

If you are changing prompt behavior, read:

- `addon/anki_short_story/prompt_pipeline/core.py`
- `addon/anki_short_story/prompt_pipeline/normal_mode.py`
- `addon/anki_short_story/prompt_pipeline/annotated_mode.py`
- `addon/anki_short_story/prompt_validator.py`

### 2. Settings webview

- source: `settings_ui/src/`
- compiled bundle: `addon/anki_short_story/templates/settings/settings_bundle.{js,css}`
- host shell: `addon/anki_short_story/settings/__init__.py`
- initial state builder: `addon/anki_short_story/settings/initial_state.py`
- bridge dispatcher: `addon/anki_short_story/settings/commands.py`

### 3. Story webview

- source: `story_ui/src/`
- compiled bundle: `addon/anki_short_story/templates/story_svelte/story_bundle.{js,css}`
- host shell: `addon/anki_short_story/story_dialog.py`
- initial state builder: `addon/anki_short_story/story_initial_state.py`
- bridge dispatcher: `addon/anki_short_story/story_dialog_commands.py`

## How the webviews are rendered

Both dialogs use the same pattern:

1. build a Python-side initial-state object
2. serialize it into `window.__INITIAL_STATE__`
3. inline bundle CSS and JS
4. mount the Svelte app on `<div id="app">`

Neither dialog loads assets from a dev server at runtime.

## Build commands

After changing frontend code:

```bash
python3 scripts/dev.py build
python3 scripts/dev.py build-ui
python3 scripts/dev.py build-story
```

## Bridge contracts

### Story bridge

`story_ui` communicates with Python through `story_ui/src/lib/bridge.ts` and `story_dialog_commands.py`.

Current top-level command prefixes are:

- `open_browser:`
- `open_settings`
- `toggle_view_mode`
- `async_cmd:`
- `frontend_log:`
- `tts_download:`

Current async story ops are:

- `generate_story`
- `tweak_story`
- `refresh_cards`
- `regenerate_hobo_prompt`
- `tts_play`

### Settings bridge

`settings_ui` communicates with Python through `settings_ui/src/lib/bridge.ts` and `settings/commands.py`.

Current simple commands:

- `settings_cancel`
- `settings_reset_defaults`
- `prompt_reset_defaults`

Current prefixed commands:

- `settings_save:`
- `async_cmd:`
- `frontend_log:`
- `prompt_save_state:`
- `prompt_validate:`
- `prompt_preview:`
- `prompt_js_error:`

Current async settings ops are:

- `test_api`
- `fetch_voices`
- `test_voice`
- `auto_map_field`
- `suggest_tweak`
- `open_log_folder`

## JavaScript gotchas in Anki webviews

### Scripts inside `innerHTML` do not execute

If you inject HTML with `<script>` tags through `innerHTML`, the scripts are ignored.

Wrong:

```python
web.eval(f"container.innerHTML = {json.dumps(html_with_scripts)}")
```

Right:

```python
web.eval(f"container.innerHTML = {json.dumps(html)}; {javascript_code}")
```

### Functions used by inline handlers must live on `window`

Wrong:

```javascript
(function () {
  function myHandler() {}
})();
```

Right:

```javascript
window.myHandler = function () {};
```

### Escape `</script>` inside serialized state

Both dialog shells already do this:

```python
initial_state_json = initial_state_json.replace("</script>", "<\\/script>")
```

Keep doing it whenever you inline JSON into a `<script>` tag.

### Always `json.dumps()` user-controlled data before `eval`

Never interpolate raw story text, prompt text, or card content directly into JavaScript source.

## Where to look for UI behavior

- settings root app: `settings_ui/src/App.svelte`
- story root app: `story_ui/src/App.svelte`
- story async helpers: `story_ui/src/lib/async-jobs.ts`
- settings async helpers: `settings_ui/src/lib/async-jobs.ts`
- story bridge helpers: `story_ui/src/lib/bridge.ts`
- settings bridge helpers: `settings_ui/src/lib/bridge.ts`
