# Development Setup & Dependencies

This guide covers the development environment, the two-Python problem, and how to manage dependencies across all four categories.

---

## Prerequisites

See the [README.md Development section](README.md#development) for prerequisites and first-time setup. This document focuses on **why** the setup works the way it does and **how** to manage dependencies correctly.

---

## The Two-Python Problem

This project has **two separate Python environments**. Confusing them is the most common setup mistake.

| | System Python | Anki's Bundled Python |
|---|---|---|
| **What** | `python3` on your PATH | `~/Library/Application Support/AnkiProgramFiles/.venv/bin/python3` |
| **Has** | Standard library only (for our purposes) | PyQt6, aqt, anki, pytest, ruff, mypy, and all dev tools |
| **Used for** | Running `python3 scripts/dev.py <command>` | Everything else (tests, linting, type checking, etc.) |
| **Installed by** | Homebrew, system, pyenv, etc. | Anki desktop app (on first launch) |

### How it works

`scripts/dev.py` is the **gateway**. It auto-discovers Anki's Python and dispatches all commands through it:

```
python3 scripts/dev.py test
   │                      │
   │ system Python         │
   │ (runs dev.py)         │
   ▼                      ▼
dev.py finds Anki Python → Anki Python -m pytest tests/
```

### Override Anki Python path

If auto-detection fails (non-standard install location):

```bash
cp .env.example .env
# Edit .env and set ANKI_PYTHON to the correct path
```

Platform-specific defaults:

| Platform | Default path |
|----------|-------------|
| macOS | `~/Library/Application Support/AnkiProgramFiles/.venv/bin/python3` |
| Linux | `~/.local/share/AnkiProgramFiles/.venv/bin/python3` |
| Windows | `%APPDATA%/AnkiProgramFiles/.venv/Scripts/python.exe` |

### Golden rule

> **Always go through `dev.py`.** Never run `pip`, `pytest`, `ruff`, `mypy`, or any dev tool directly from the command line.

---

## Vendored Dependencies (manual step after fresh clone)

The vendor directory (`addon/anki_short_story/vendor/`) is gitignored. After a fresh clone, populate it:

```bash
pip install --target=addon/anki_short_story/vendor/ jinja2 markupsafe
```

This is a known gap — `dev.py setup` doesn't do this yet.

---

## Dependency Categories

| Category | Where it lives | How to add | Example |
|----------|---------------|------------|---------|
| Python runtime | `addon/anki_short_story/vendor/` | Vendor manually | Jinja2, MarkupSafe |
| Python dev | `scripts/dev.py` `DEV_DEPS` + `pyproject.toml` `[dependency-groups] dev` | Edit both files, then `dev.py setup` | ruff, mypy, pytest-cov |
| Svelte runtime | `settings_ui/package.json` or `story_ui/package.json` `dependencies` | `cd <ui_dir> && npm install <pkg>` | bits-ui, clsx |
| Svelte dev | `settings_ui/package.json` or `story_ui/package.json` `devDependencies` | `cd <ui_dir> && npm install --save-dev <pkg>` | vitest, eslint |

### Python runtime dependencies (vendored)

Anki add-ons cannot declare pip dependencies at runtime (see [ARCHITECTURE.md — Vendored Dependencies](ARCHITECTURE.md#3-vendored-dependencies) for the rationale). Any library needed at runtime must be **vendored** in `addon/anki_short_story/vendor/`.

Currently vendored: **Jinja2** and **MarkupSafe**. Loaded via `sys.path.insert` in `__init__.py`.

**Adding or updating a vendored package:**

```bash
# 1. Remove old version (if updating)
rm -rf addon/anki_short_story/vendor/<pkg_name>

# 2. Install into vendor directory
pip install --target=addon/anki_short_story/vendor/ <pkg>==<version>

# 3. Clean up metadata (not needed at runtime)
rm -rf addon/anki_short_story/vendor/*.dist-info

# 4. Verify
python3 scripts/dev.py test
```

**Note:** `vendor/` is gitignored but **included** in `.ankiaddon` releases by `scripts/release.py`. All tool configs (ruff, mypy, coverage, bandit, deptry) exclude it from analysis.

### Python dev dependencies (dual-listed)

Dev tools (pytest, ruff, mypy, etc.) are installed into **Anki's Python** — not system Python. They are listed in **two places that must stay in sync**:

1. `DEV_DEPS` list in `scripts/dev.py` (around line 50) — used by `dev.py setup` to pip install
2. `[dependency-groups] dev` in `pyproject.toml` (around line 10) — used by deptry and IDE tooling

**Adding a Python dev dependency:**

```bash
# 1. Add to DEV_DEPS in scripts/dev.py
# 2. Add to [dependency-groups] dev in pyproject.toml
# 3. Install
python3 scripts/dev.py setup
# 4. Verify
python3 scripts/dev.py info
```

### Svelte dependencies (npm)

Managed via `settings_ui/package.json` and `story_ui/package.json`. Lockfiles (`package-lock.json`) are committed.

```bash
cd settings_ui && npm install <pkg>              # settings runtime dep
cd story_ui && npm install <pkg>                 # story runtime dep

python3 scripts/dev.py build          # rebuild all Svelte bundles
python3 scripts/dev.py build-ui       # rebuild settings bundle only
python3 scripts/dev.py build-story    # rebuild story bundle only
python3 scripts/dev.py test-svelte    # run settings Svelte tests
python3 scripts/dev.py test-story-svelte  # run story Svelte tests
```

---

## Common Mistakes

| Mistake | Why it's wrong | Correct approach |
|---------|---------------|-----------------|
| `pip install <pkg>` | Installs into system Python, not Anki's | `python3 scripts/dev.py setup` (for dev deps) or vendor manually (for runtime deps) |
| `uv add <pkg>` | This project doesn't use uv for dep management | Edit `pyproject.toml` + `dev.py` manually, then `dev.py setup` |
| `pytest tests/` | Runs on system Python — missing aqt, anki, PyQt6 | `python3 scripts/dev.py test` |
| `ruff check` / `mypy` | Same problem — wrong Python | `python3 scripts/dev.py lint` / `python3 scripts/dev.py typecheck` |
| Adding dev dep to only `pyproject.toml` | `dev.py setup` won't install it (reads `DEV_DEPS` list) | Add to **both** `dev.py` and `pyproject.toml` |
| Adding dev dep to only `dev.py` | deptry and IDE tooling won't see it | Add to **both** |
| Adding runtime dep to `pyproject.toml` | Anki doesn't read `pyproject.toml` — the dep won't be available | Vendor it into `addon/anki_short_story/vendor/` |

---

## Running dev commands

All dev commands go through `dev.py` — see [TESTING.md](TESTING.md) for the full command reference. Quick start: `python3 scripts/dev.py help`.
