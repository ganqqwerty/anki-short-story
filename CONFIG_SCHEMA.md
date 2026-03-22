# Config Schema Reference

Read this when working on config structure, settings UI, or `config_migration.py`.

---

## Config Structure

The canonical machine-readable schema is [`addon/anki_short_story/config.schema.json`](addon/anki_short_story/config.schema.json) (JSON Schema draft-07). It defines all fields, types, enums, descriptions, and examples.

Default values live in [`addon/anki_short_story/config.json`](addon/anki_short_story/config.json).

Configuration is stored via `mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__))`.

Validate with: `python3 scripts/dev.py config-schema`

---

## Config Migration

On startup, `config_migration.py` deep-merges `config.json` defaults into the user's saved config so new nested keys (e.g. `tts.gemini`) are picked up automatically. See `ARCHITECTURE.md` for details.

---

## Accessing Config

- Field mappings: `config.get("mappings", {})`
- LLM settings: `config.get("llm", {})`
- Card selection: `config.get("card_selection", {})`
- Prompt variables: `config.get("prompt_variables", [])`
- Show story on congrats: `config.get("show_story_on_congrats", True)`
- Tweaks: `config.get("tweaks", [])`
- Debug logging: `config.get("debug_logging", False)`

---

## Note Type Mapping

A note type only appears on the congrats page if all three fields (target_word, definition, target_sentence) are mapped. Partial or missing mappings cause that note type to be skipped.
