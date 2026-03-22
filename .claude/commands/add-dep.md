Guide for adding or updating a dependency. Read `DEVELOPMENT.md` for full context.

## Decision tree

Determine the dependency category first:

1. **Is it needed at add-on runtime** (by code in `addon/anki_short_story/`)?
   → **Python runtime dep** — must be vendored into `addon/anki_short_story/vendor/`

2. **Is it a Python dev tool** (linter, test framework, type checker, etc.)?
   → **Python dev dep** — dual-listed in `scripts/dev.py` and `pyproject.toml`

3. **Is it for the Svelte settings UI** (`settings_ui/`)?
   → **Svelte runtime dep** (`npm install`) or **Svelte dev dep** (`npm install --save-dev`)

## Procedures

### Python runtime dep (vendor)

Anki add-ons cannot pip install at runtime. The package must be bundled.

- [ ] `pip install --target=addon/anki_short_story/vendor/ <pkg>==<version>`
- [ ] Remove `.dist-info/` directories: `rm -rf addon/anki_short_story/vendor/*.dist-info`
- [ ] Verify vendor loading works: `python3 scripts/dev.py test`
- [ ] If the package has sub-dependencies, ensure they are also in `vendor/`

### Python dev dep (dual-listed)

Both locations must stay in sync — one is used by `dev.py setup`, the other by deptry and IDE tooling.

- [ ] Add the package name to `DEV_DEPS` list in `scripts/dev.py` (around line 50)
- [ ] Add the package name to `[dependency-groups] dev` in `pyproject.toml`
- [ ] Run `python3 scripts/dev.py setup` to install into Anki's Python
- [ ] If adding a new `dev.py` command for it, add the `cmd_*` function and register it in the `COMMANDS` dict
- [ ] Verify: `python3 scripts/dev.py check`

### Svelte runtime dep

- [ ] `cd settings_ui && npm install <pkg>`
- [ ] Rebuild bundle: `python3 scripts/dev.py build-ui`
- [ ] Verify: `python3 scripts/dev.py test-svelte`

### Svelte dev dep

- [ ] `cd settings_ui && npm install --save-dev <pkg>`
- [ ] Verify: `python3 scripts/dev.py test-svelte`

## Anti-patterns — NEVER do these

- **NEVER** run `pip install <pkg>` without `--target` for runtime deps — it installs into the wrong place
- **NEVER** run `pip install <pkg>` into system Python for dev deps — use `python3 scripts/dev.py setup`
- **NEVER** run `uv add <pkg>` — this project does not use uv for dependency management
- **NEVER** run `pytest`, `ruff`, `mypy`, or any dev tool directly — always go through `python3 scripts/dev.py <cmd>`
- **NEVER** add a Python dev dep to only one of the two locations — both `scripts/dev.py` `DEV_DEPS` and `pyproject.toml` `[dependency-groups] dev` must be updated together
- **NEVER** add a runtime dep to `pyproject.toml` instead of vendoring it — Anki doesn't read `pyproject.toml`
