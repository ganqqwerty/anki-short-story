# Development Setup & Dependencies

This guide covers the development environment, the two-Python setup, vendored runtime dependencies, the two frontend workspaces, and the separate hosted backend workspace.
## dev.py

scripts/dev.py defines useful scripts. Prefer running these scripts to running custom commands

## Prerequisites

- Anki 25.09 installed and launched at least once
- Node.js and npm if you plan to modify `settings_ui/`, `story_ui/`, or `backend/`
- system `python3` to run `scripts/dev.py`

Quick environment check:

```bash
python3 scripts/dev.py info
```

## The two-Python setup

This project intentionally uses two Python environments:

| | System Python | Anki Python |
|---|---|---|
| Typical path | `python3` on your PATH | `~/Library/Application Support/AnkiProgramFiles/.venv/bin/python3` |
| Used for | running `scripts/dev.py` | pytest, mypy, ruff, import-linter, e2e, and any runtime code that needs `aqt`/`anki` |
| Contains | whatever your machine has | Anki's bundled packages including `aqt`, `anki`, and PyQt |

`scripts/dev.py` is the gateway between them:

```text
python3 scripts/dev.py test
  -> dev.py discovers Anki Python
  -> Anki Python runs pytest
```

If discovery fails, set `ANKI_PYTHON` in `.env`.

## First-time setup

```bash
python3 scripts/dev.py setup
```

`setup` currently does three things:

- installs Python dev tools into Anki's Python
- creates the `addons21/1000000001` symlink when supported
- runs `npm install --legacy-peer-deps` in both UI projects

The managed backend in `backend/` is intentionally separate. Install and run it from its own workspace:

```bash
cd backend
npm install
```

## Vendored runtime dependencies

Runtime Python packages cannot be assumed to exist inside Anki, so they must be vendored under `addon/anki_short_story/vendor/`.

Current vendored packages:

- `jinja2`
- `markupsafe`

Important: `dev.py setup` does not currently repopulate `vendor/` after a fresh clone. If `vendor/` is missing, install manually:

```bash
pip install --target=addon/anki_short_story/vendor/ jinja2 markupsafe
rm -rf addon/anki_short_story/vendor/*.dist-info
```

`__init__.py` prepends `vendor/` to `sys.path` before importing anything that depends on it.

## Python dev dependencies

There are two relevant dependency lists:

- `scripts/dev.py` `DEV_DEPS`: what `dev.py setup` installs into Anki Python
- `pyproject.toml` `[dependency-groups].dev`: project metadata used by tooling and editors

Keep them aligned for any new tool you expect `dev.py setup` to install. Some entries in `pyproject.toml` are intentionally broader because they document bundled or vendored expectations too.

Typical workflow when adding a Python dev tool:

1. add it to `DEV_DEPS` if `setup` should install it
2. add it to `[dependency-groups].dev`
3. run `python3 scripts/dev.py setup`
4. verify with `python3 scripts/dev.py info` or the relevant command

## Node workspaces

There are three separate Node workspaces:

- `settings_ui/`
- `story_ui/`
- `backend/`

`settings_ui/` and `story_ui/` currently use:

- Svelte 5
- Vite
- TypeScript
- Vitest
- Tailwind v4 tooling
- `bits-ui`, `clsx`, and `tailwind-merge`

Useful commands:

```bash
python3 scripts/dev.py build
python3 scripts/dev.py build-ui
python3 scripts/dev.py build-story
python3 scripts/dev.py test-svelte
python3 scripts/dev.py test-story-svelte
```

Bundle outputs live in:

- `addon/anki_short_story/templates/settings/`
- `addon/anki_short_story/templates/story_svelte/`

`backend/` is a standalone Next.js + TypeScript app for hosted auth, billing, and managed LLM forwarding. Its commands live in `backend/package.json`.

Useful backend commands:

```bash
cd backend
npm install
npm run dev
npm run test
npm run lint
npm run typecheck
npm run check
npm run build
npm run db:generate
npm run db:push
```

`npm run build` evaluates server code during the Next.js build, so local build
verification also needs a real `DATABASE_URL` in `backend/.env.local`.

## Common mistakes

| Mistake | Why it is wrong | Correct approach |
|---------|------------------|------------------|
| `pytest tests/` | runs on the wrong Python and may miss `aqt`/`anki` | `python3 scripts/dev.py test` |
| `ruff check` or `mypy` directly | same environment problem | `python3 scripts/dev.py lint` / `typecheck` |
| `pip install <tool>` in system Python | does not help the Anki runtime | use `python3 scripts/dev.py setup` |
| adding a runtime dependency to `pyproject.toml` only | Anki will not see it at runtime | vendor it under `addon/anki_short_story/vendor/` |
| forgetting to rebuild bundles | Anki still loads the old committed JS/CSS | run `python3 scripts/dev.py build` |
| assuming `python3 scripts/dev.py setup` installs backend deps | `setup` only prepares the add-on and Svelte UI workspaces | run `cd backend && npm install` separately |
| assuming backend `npm run build` does not need env | Next.js build reaches database-configured code paths | set `DATABASE_URL` in `backend/.env.local` first |

## Recommended workflow

Add-on change:

```bash
python3 scripts/dev.py test
python3 scripts/dev.py check
python3 scripts/dev.py test-e2e
```

Hosted backend change:

```bash
cd backend
npm run check
npm run build
```

Frontend change:

```bash
python3 scripts/dev.py test-svelte
python3 scripts/dev.py test-story-svelte   # if story UI changed
python3 scripts/dev.py build
python3 scripts/dev.py test-e2e
```

For the full command reference, see [TESTING.md](TESTING.md).
