# Config Schema Reference

Read this when working on config structure, the settings UI, or story initial state.

## Canonical sources

- schema: [`addon/anki_short_story/config.schema.json`](addon/anki_short_story/config.schema.json)
- shipped defaults: [`addon/anki_short_story/config.json`](addon/anki_short_story/config.json)

Validate with:

```bash
python3 scripts/dev.py config-schema
```

Runtime config is read through `mw.addonManager.getConfig(...)` and persisted with `writeConfig(...)`.

## Current top-level keys

The persisted config currently contains:

- `$schema`
- `mappings`
- `card_selection`
- `llm`
- `tts`
- `prompt_variables`
- `show_story_on_congrats`
- `always_show_hobo_mode`
- `annotated_mode`
- `target_language`
- `translation_language`
- `tooltip_trigger`
- `card_view_mode`
- `debug_logging`
- `tweaks`

## Key nested structures

### `mappings`

Per-note-type mapping keyed by stringified model ID:

```json
{
  "1234567890": {
    "target_word": "Word",
    "definition": "Meaning",
    "target_sentence": "Sentence"
  }
}
```

A note type is only eligible for extraction when all three fields are mapped.

### `card_selection`

Current keys:

- `limit`
- `days_back`
- `strategy`
- `suspended`
- `randomize_order`

Current enums:

- `strategy`: `most_fails`, `most_fails_hards`, `hardest`, `fragile`, `forgotten`
- `suspended`: `exclude`, `include`, `only`

### `llm`

Current keys:

- `provider`
- `api_key`
- `model`
- `prompt_template`
- `prompt_card_fields`
- `max_tokens`
- `max_prompt_tokens`

Current provider enum:

- `openai`
- `anthropic`
- `gemini`
- `grok`
- `deepseek`
- `qwen`
- `gigachat`
- `local`

`prompt_card_fields` controls which fields appear in the backend-generated XML card block.

### `tts`

Current keys:

- `provider`
- `auto_generate`
- `openai`
- `elevenlabs`
- `gemini`

### `prompt_variables`

Each variable object currently uses:

- `name`
- `values`
- `use_in_prompt`

`use_in_prompt` is consumed only by `prompt_pipeline.core`; it controls whether a chosen variable value is appended into the human-readable variable block of the final prompt.

## Runtime-derived behavior

Some UI/runtime fields are derived from persisted config rather than stored separately:

- `story_initial_state.py` derives `clickable_words` from `not annotated_mode`
- Hobo Mode is derived from `always_show_hobo_mode` or a missing/blank API key
- `tts_configured` is derived from `tts.provider` plus the provider-specific API key

## Important invariants

- Annotated mode requires both `target_language` and `translation_language`
- Annotated mode is supported only by `openai`, `gemini`, and `local`
- `tooltip_trigger` enum is `click` or `modifier_hover`
- `card_view_mode` enum is `compact` or `detailed`
- `max_prompt_tokens` is enforced for both initial generation and follow-up tweaks
- Prompt templates are instruction templates; they do not directly consume `cards`/`card` bindings

## Access patterns in production code

Common reads:

- `config.get("mappings", {})`
- `config.get("llm", {})`
- `config.get("card_selection", {})`
- `config.get("tts", {})`
- `config.get("prompt_variables", [])`
- `config.get("show_story_on_congrats", True)`
- `config.get("always_show_hobo_mode", False)`
- `config.get("annotated_mode", False)`
- `config.get("target_language", "")`
- `config.get("translation_language", "")`
- `config.get("tooltip_trigger", "click")`
- `config.get("card_view_mode", "compact")`
- `config.get("tweaks", [])`
- `config.get("debug_logging", False)`

## Schema change checklist

There is no runtime migration layer. If you change the persisted schema:

1. update `config.schema.json`
2. update `config.json`
3. update any settings/story TypeScript types that mirror it
4. update docs and tests
