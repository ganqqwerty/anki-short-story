# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Anki add-on project. Add-ons are written in Python and live in `addon/`. Each subdirectory under `addon/` is one add-on. Remote: https://github.com/ganqqwerty/anki-short-story.git

## Layout

```
addon/
  hello_world/          — minimal hello-world add-on (entry point: __init__.py)
DEBUGGING.md            — how to connect add-ons to Anki, how to debug (read this first)
CLAUDE.md               — this file
```

## Key facts

- Anki desktop add-ons are **Python**, not Java. The IntelliJ `.idea/` config is a leftover from project init.
- Anki on this machine is version **25.09** (uv-based launcher) and uses **Python 3.13.5**.
- Add-ons directory: `~/Library/Application Support/Anki2/addons21/`
- Each add-on is symlinked from `addons21/<numeric-id>` into `addon/<name>/` in this repo. The symlink for `hello_world` already exists at id `1000000001`.
- To re-symlink (e.g. after cloning fresh):
  ```bash
  ln -sf /Users/iuriikatkov/IdeaProjects/anki-short-story/addon/hello_world \
         "$HOME/Library/Application Support/Anki2/addons21/1000000001"
  ```
- **No build step.** Anki loads `__init__.py` directly. Edit the file, restart Anki, done.

## Debugging

Read `DEBUGGING.md` for the full guide. Short version:

| Method | When to use |
|--------|------------|
| Anki error popup | Automatic on load crash — gives full traceback |
| `showInfo("...")` | Quick value check — shows a popup in Anki |
| `print(...)` | Launch Anki from terminal to see stdout |
| VS Code + debugpy | Full breakpoints — set `DEBUG_ANKI=1` before launch, attach in VS Code |

## Anki API source (CRITICAL — read before using any Anki API)

Anki's API changes between versions. Do **not** rely on memory or training data for hook names,
class attributes, or function signatures. Always read the actual installed source first:

```
ANKI_SRC=~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages
```

Key files to read before writing add-on code:

| File | What it contains |
|------|-----------------|
| `aqt/gui_hooks.py` | All GUI hooks and their signatures (e.g. `profile_did_open`) |
| `aqt/main.py` | The `AnkiQt` class (`mw`) — what attributes and methods it actually has |
| `aqt/utils.py` | Helper functions (`showInfo`, `showQuestion`, etc.) |
| `anki/hooks.py` + `anki/hooks_gen.py` | Legacy and generated backend hooks |
| `aqt/editor.py` | Editor hooks and the `Editor` class |
| `aqt/reviewer.py` | Reviewer hooks |
| `anki/collection.py` | The collection object (`mw.col`) API |
| `anki/notes.py` | Note object and operations |
| `anki/decks.py` | Deck operations |

## IDE

Use **VS Code** for Python/add-on work (has Python extension + debugpy). IntelliJ on this machine does not have the Python plugin.
