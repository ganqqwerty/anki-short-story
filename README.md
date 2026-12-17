# Anki Short Story

An Anki add-on that turns your recently missed or fragile cards into short stories, annotated reading passages, or copy-paste prompts for external LLMs.

[Download Anki Short Story 0.4.0](https://github.com/ganqqwerty/anki-short-story/releases/download/v0.4.0/anki-short-story-0.4.0.ankiaddon) · [Release notes](https://github.com/ganqqwerty/anki-short-story/releases/tag/v0.4.0)

![The story generator uses three German cards in a short story. Blue words link back to the cards.](docs/images/story.png)

## What's new in 0.4.0

- Pick a suggested model in **AI services** or type your own model ID. Choosing a model keeps your API key.
- Use Gemini 3.8 Flash or Flash-Lite for speech. ElevenLabs now uses the model you select.
- Gemini keeps system instructions separate from the conversation. The hosted backend also uses updated OpenAI and Gemini request formats.

**Upgrading?** The add-on keeps your saved model IDs. If you use a Gemini 2.5 preview voice model, open **Text-to-Speech** and choose `gemini-3.8-flash-tts`. [OpenAI plans to retire its Speech API models on January 6, 2027](https://developers.openai.com/api/docs/guides/text-to-speech). For continued audio playback, use Gemini or ElevenLabs.

## Overview

The add-on collects cards from the current deck using review-history or FSRS-based strategies, extracts the mapped word/definition/sentence fields, and opens a Svelte-powered story dialog. From there you can:

- generate a normal story with an in-app LLM provider
- generate an annotated story with sentence and token translations
- tweak an existing story
- play or download TTS audio
- fall back to Hobo Mode when you want to paste the prompt into an external chat UI instead of calling an API directly

## Features

- Multiple LLM providers: `openai`, `anthropic`, `gemini`, `grok`, `deepseek`, `qwen`, `gigachat`, and `local`
- See [story models and provider APIs](https://github.com/ganqqwerty/anki-short-story/blob/v0.4.0/CONFIG_SCHEMA.md#llm) for each provider's default model.
- Managed-backend workspace for hosted auth, billing, and curated OpenAI/Gemini forwarding
- Multiple entry points: overview button, auto-open on review completion, reviewer More menu, deck browser context menu, and Tools menu
- Configurable card selection: `most_fails`, `most_fails_hards`, `hardest`, `fragile`, `forgotten`
- Field mapping per note type, including automatic field-mapping suggestions
- Prompt-template editing with validation, preview, prompt variables, and selectable XML card fields
- Annotated mode with structured-output validation, word tooltips, and card-link recovery
- TTS support for OpenAI, ElevenLabs, and Gemini
- Hobo Mode for external provider links when no API key is configured or when forced in settings
- Svelte 5 UIs for both settings and the story dialog, bundled into the add-on so users do not need Node.js

## Requirements

- Anki 25.09 or later
- Use Anki's bundled Python; no separate Python installation is needed
- At least one mapped note type with `target_word`, `definition`, and `target_sentence`
- An API key for in-app generation, unless you plan to use Hobo Mode only

We tested version 0.4.0 on macOS with Anki 25.09.4. We have not tested this release on Windows or Linux.

## Installation

### Users

1. In Anki, open **Tools → Add-ons → Install from file**.
2. Select `anki-short-story-0.4.0.ankiaddon` and restart Anki.
3. Open **Tools → Anki Short Story → Short Story Settings**. Map your fields and choose a provider.

### Developers

```bash
git clone --branch v0.4.0 https://github.com/ganqqwerty/anki-short-story.git
cd anki-short-story
python3 scripts/dev.py setup
```

`setup` installs Python dev tools into Anki's bundled Python, installs npm dependencies for both UI bundles, and creates the `addons21/1000000001` symlink when possible.

If you want to work on the hosted backend too:

```bash
cd backend
npm install
```

## Usage

Open settings from `Tools → Anki Short Story → Short Story Settings`, map your note types, configure an LLM provider, then generate stories from any of these entry points:

- the overview bottom-bar button: `Generate Short Story`
- automatic popup when a review session finishes, if `show_story_on_congrats` is enabled
- reviewer context menu: `Generate Short Story`
- deck browser context menu: `Generate Short Story`
- Tools submenu: `Anki Short Story → Generate Story → <deck>`

### Review the card table

Click **Detailed view** to see each word, its meaning, an example sentence, and how often you missed it. Click a word to open it in Anki’s browser. Use **×** to leave a card out of this story.

![Detailed view with three German words, English definitions, example sentences, and failure counts](docs/images/card-table.png)

## Settings Overview

### Choose which cards to include

Open **Story generation params** to set the number of words, how many days to look back, and whether the story dialog starts in compact or detailed view.

![Story generation params with 10 words, reviews from today, and compact view selected](docs/images/story-parameters.png)

### Choose the language and genre

Open **Prompt** to set the story and translation languages. Select **Genre** to edit the list of possible story types. You can also set the tone under **Vibe** and choose a **Main Subject**.

![Prompt settings for a German story with English translations and the list of genre choices open](docs/images/prompt.png)

### Choose a provider and model

![AI services settings with suggested OpenAI models, an empty API key field and token limits](docs/images/settings.png)

Use the buttons below **Model** to try another model from the same provider. Switching providers clears the API key and fills in the new default.

### All settings tabs

- `AI services`: provider, model, token limits, API testing
- `Prompt`: instruction template, languages, prompt-card fields, variables, validation, preview
- `Fields for the stories`: note-type mappings and auto-mapping
- `Text-to-Speech`: provider, voice, model, and test playback
- `Story generation params`: card-selection defaults, view mode, Hobo Mode, logging
- `Tweak buttons`: buttons that ask LLM to change the story
- `Annotated mode`: click a word to see its translation or use the button at the end of a sentence to translate the whole sentence.

Important behavior:

- only fully mapped note types are eligible for story extraction
- annotated mode requires `target_language` and `translation_language`
- annotated mode is only supported by `openai`, `gemini`, and `local`
- when no API key is present, the story dialog opens in Hobo Mode automatically

## Development

The [0.4.0 source tree](https://github.com/ganqqwerty/anki-short-story/tree/v0.4.0) includes three parts.

- the Anki add-on in `addon/anki_short_story/`
- the settings UI in `settings_ui/` and story UI in `story_ui/`
- the hosted managed-backend app in `backend/`

The Python add-on itself has no build step, but both Svelte UIs do. After editing frontend files, rebuild the bundles:

```bash
python3 scripts/dev.py build
```

Common commands:

```bash
python3 scripts/dev.py test
python3 scripts/dev.py test-e2e
python3 scripts/dev.py test-svelte
python3 scripts/dev.py test-story-svelte
python3 scripts/dev.py check
python3 scripts/dev.py info
```

Backend workspace commands:

```bash
cd backend
npm run dev
npm run check
npm run build
```

See [ARCHITECTURE.md](https://github.com/ganqqwerty/anki-short-story/blob/v0.4.0/ARCHITECTURE.md), [TESTING.md](https://github.com/ganqqwerty/anki-short-story/blob/v0.4.0/TESTING.md), [CONFIG_SCHEMA.md](https://github.com/ganqqwerty/anki-short-story/blob/v0.4.0/CONFIG_SCHEMA.md), [WEBVIEW_AND_TEMPLATES.md](https://github.com/ganqqwerty/anki-short-story/blob/v0.4.0/WEBVIEW_AND_TEMPLATES.md), and [DEBUGGING.md](https://github.com/ganqqwerty/anki-short-story/blob/v0.4.0/DEBUGGING.md).

## Troubleshooting

If no cards appear:

- confirm you pressed `Again` or selected a strategy that matches your recent history
- confirm the note type is fully mapped
- increase `Days back` or change the strategy in the story dialog

If generation fails:

- verify the API key, provider, and model in settings
- check the log file shown in the settings dialog
- try Hobo Mode to confirm the prompt itself is sane

If annotated mode is unavailable:

- switch to `openai`, `gemini`, or `local`
- fill in both prompt-language fields in the Prompt tab

## Support

- Issues: https://github.com/ganqqwerty/anki-short-story/issues
- Repository docs: start with [AGENTS.md](https://github.com/ganqqwerty/anki-short-story/blob/v0.4.0/AGENTS.md)
