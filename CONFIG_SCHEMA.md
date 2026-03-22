# Config Schema Reference

Read this when working on config structure, settings UI, or `config_migration.py`.

---

## Config Structure

Configuration is stored via `mw.addonManager.getConfig(mw.addonManager.addonFromModule(__name__))` and has four main sections:

```python
{
    "_config_version": 1,         # config schema version (managed by config_migration.py)
    "mappings": {
        "<model_id>": {           # str(note_type_id)
            "target_word": "field_name",
            "definition": "field_name",
            "target_sentence": "field_name"
        },
        # ... one entry per configured note type
    },
    "llm": {
        "provider": "openai",     # or "anthropic", "gemini"
        "api_key": "sk-...",
        "model": "gpt-4o-mini",
        "prompt_template": "...", # Jinja2 template string
        "max_tokens": 1000,
        "max_prompt_tokens": 20000  # max estimated tokens for prompts sent to LLM
    },
    "card_selection": {
        "limit": 10,                   # number of words to include in story
        "days_back": 0,                # 0 = today only, 1 = today + yesterday, etc.
        "strategy": "most_fails",      # most_fails, most_fails_hards, hardest, fragile, forgotten
        "suspended": "exclude",        # exclude, include, only
        "randomize_order": false       # shuffle card order before truncating to limit
    },
    "tts": {
        "provider": "",                # openai, elevenlabs, gemini, or "" to disable
        "openai": {
            "api_key": "",
            "voice": "alloy",
            "model": "gpt-4o-mini-tts"
        },
        "elevenlabs": {
            "api_key": "",
            "voice_id": "",
            "voice_name": ""
        },
        "gemini": {
            "api_key": "",
            "voice": "Kore",
            "model": "gemini-2.5-flash-preview-tts"
        }
    },
    "prompt_variables": [            # user-defined variables for the prompt template
        {"name": "Story_Genre", "values": ["short story", "mystery story"]},
        # On each generation, one value per variable is chosen randomly
        # and injected into the Jinja2 template context (e.g. {{ Story_Genre }})
    ],
    "show_story_on_congrats": true,  # auto-open story dialog after review
    "always_show_hobo_mode": false,  # show Hobo Mode even when API key is set
    "clickable_words_in_story": true, # make target words in story clickable
    "tweaks": [                      # tweak buttons shown after story generation
        {"label": "Shorter", "prompt": "Make the story shorter"},
        {"label": "Simpler", "prompt": "Use simpler vocabulary"}
    ],
    "debug_logging": false           # enable DEBUG level logging (requires restart)
}
```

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
