# Anki Short Story

An Anki add-on that generates AI-powered stories from the words you struggled with during your review sessions.

## Overview

Automatically detects cards you pressed "Again" on during reviews and generates AI-powered stories incorporating those words. Reinforces vocabulary through contextual narrative learning.

## Features

- **Automatic problematic card detection** - Tracks cards you press "Again" on during review sessions
- **AI story generation** - Uses OpenAI to generate contextual stories with your problematic words
- **Configurable note type mappings** - Map your note types' fields to Word, Definition, and Sentence roles
- **Flexible card selection** - Control how many words to include and how far back to look
- **Customizable prompts** - Edit the Jinja2 template used to generate story prompts
- **Deck-specific** - Only shows problematic cards from the deck you just reviewed
- **Template-based UI** - Clean, maintainable HTML generation using Jinja2

## Requirements

- Anki 25.09 or later (uses Python 3.13.5)
- OpenAI API key (Anthropic support planned)
- Note types with at least three fields mappable to: Word, Definition, and Sentence

## Installation

### For Users

1. Download the add-on from AnkiWeb (coming soon)
2. Install via Anki: Tools → Add-ons → Get Add-ons
3. Restart Anki

### For Developers

1. Clone this repository:
   ```bash
   git clone https://github.com/ganqqwerty/anki-short-story.git
   cd anki-short-story
   ```

2. Create symlink to Anki add-ons directory:
   ```bash
   ln -sf "$(pwd)/addon/anki_short_story" \
          "$HOME/Library/Application Support/Anki2/addons21/1000000001"
   ```

3. Restart Anki

Changes to code are reflected immediately via symlink (restart Anki to reload).

## Configuration

Access settings via **Tools → Anki Short Story → Short Story Settings**.

### Tab 1: Fields for the Stories

Map your note types' fields to the three roles used by the add-on:

- **Target Word** - The word you're learning
- **Definition** - Translation or explanation
- **Sentence** - Example sentence with the word

**Example mapping for "Basic" note type:**
- Target Word: → Front
- Definition: → Back
- Sentence: → Example

**Important**: A note type only appears on the congrats page if all three fields are mapped. Unmapped or partially mapped note types are skipped.

### Tab 2: AI Services

Configure your LLM provider:

- **OpenAI API Key** - Your API key (sk-...)
- **Model** - Which model to use (default: gpt-4o-mini)
- **Prompt Template** - Jinja2 template for story generation (see `settings_ai_tab.py` for default template)

Customize the template to change story style, language, or format. Template has access to a `cards` variable with word, definition, sentence, and again_count fields.

### Tab 3: Story Generation Params

Control card selection:

- **Number of words to include** - 5, 10, or 15 (default: 10)
- **Days back** - How many days to look back for problematic cards
  - 0 = today only (default)
  - 1 = today + yesterday
  - 2 = today + yesterday + day before, etc.

## Usage

1. **Review cards** in Anki as normal
2. **Press "Again"** on cards you're struggling with
3. **Finish your review session**
4. On the **congrats page**, you'll see:
   - List of problematic cards from this session
   - **"Generate Story" button**
5. **Click "Generate Story"**
   - Story appears below the button (generated in background)
   - May take a few seconds depending on API response time

### If you see "not configured yet" message

This means you have problematic cards, but their note types aren't mapped yet:

1. Go to **Tools → Add-ons → Anki Short Story → Config**
2. Find your note type in the **"Fields for the stories"** tab
3. Map all three fields: Word, Definition, and Sentence
4. Click **OK** and finish another review session

## How It Works

Queries Anki's review log for cards you pressed "Again" on today, filters to current deck, extracts configured fields, and displays on congrats page. Story generation happens in background thread via OpenAI API. See ARCHITECTURE.md for technical details.

## Development

**Prerequisites:**
- [Anki 25.x](https://apps.ankiweb.net/) installed and launched once
- [Node.js 18+](https://nodejs.org/) (for settings UI; optional for backend-only work)

**First-time setup:**

```bash
git clone https://github.com/ganqqwerty/anki-short-story.git
cd anki-short-story
python3 scripts/dev.py setup
```

This auto-detects Anki's Python, installs dev tools (ruff, mypy, radon, pytest-cov,
import-linter), creates the add-on symlink, and installs npm dependencies. If Anki
isn't found, it tells you how to set the path via a `.env` file (see `.env.example`).

**Day-to-day:**

```bash
python3 scripts/dev.py test     # unit + architecture tests
python3 scripts/dev.py lint     # ruff linter
python3 scripts/dev.py check    # full QC suite
python3 scripts/dev.py help     # show all commands
```

See [ARCHITECTURE.md](ARCHITECTURE.md), [TESTING.md](TESTING.md), [DEBUGGING.md](DEBUGGING.md).

## Troubleshooting

### Story generation fails with API error

- Check your API key is correct in settings
- Verify you have OpenAI credits remaining
- Check your internet connection

### No problematic cards showing

- Verify you pressed "Again" on at least one card
- Check that the card's note type is mapped in settings
- Ensure all three fields (Word, Definition, Sentence) are mapped

### "Generate Story" button doesn't appear

- Check browser console for JavaScript errors (View → Developer → Console in Anki)
- Try restarting Anki
- Verify the add-on is enabled (Tools → Add-ons)

### Settings changes not taking effect

- Click "OK" (not just close the dialog)
- Finish a new review session to see changes

## Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure `pytest` and `ruff check` pass
5. Submit a pull request

## License

[Add license information here]

## Credits

Developed by [ganqqwerty](https://github.com/ganqqwerty)

## Support

- Report issues: https://github.com/ganqqwerty/anki-short-story/issues
- Questions: [Add support channel if applicable]
