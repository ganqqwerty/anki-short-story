# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Anki desktop add-on. Add-ons are written in Python and live in `addon/`. Each subdirectory under `addon/` is one add-on. Remote: https://github.com/ganqqwerty/anki-short-story.git

## Documentation Maintenance

After any major refactoring — adding/removing/renaming modules, changing config schema, adding hooks, changing layer architecture, or completing a migration phase — run `/doc-maintain` to audit and update documentation. The skill contains the full checklist of what to sync and how to verify.

## Layout

| Directory | Contents |
|-----------|----------|
| `addon/anki_short_story/` | The add-on package (Python source) |
| `addon/anki_short_story/settings/` | Settings dialog package (QDialog shell + Svelte bridge) |
| `addon/anki_short_story/settings/auto_mapping/` | LLM-based automatic field mapping |
| `addon/anki_short_story/templates/` | Svelte build output (settings + story bundles) |
| `addon/anki_short_story/vendor/` | Bundled dependencies (Jinja2, MarkupSafe) |
| `tests/` | Unit + architecture tests |
| `tests/test_architecture/` | Architecture boundary enforcement (14 active rules) |
| `e2e/` | End-to-end tests (real Qt widgets, real Anki runtime) |
| `scripts/` | `dev.py` (task runner), `release.py` (build .ankiaddon) |
| `settings_ui/` | Svelte 5 + TypeScript source for settings UI |
| `story_ui/` | Svelte 5 + TypeScript source for story dialog UI |

## Key facts

- Anki desktop add-ons are **Python**, not Java. The IntelliJ `.idea/` config is a leftover from project init.
- Anki on this machine is version **25.09** (uv-based launcher) and uses **Python 3.13.5**.
- Add-ons directory: `~/Library/Application Support/Anki2/addons21/`
- Each add-on is symlinked from `addons21/<numeric-id>` into `addon/<name>/` in this repo. The symlink for `anki_short_story` already exists at id `1000000001`.
- To re-symlink (e.g. after cloning fresh):
  ```bash
  ln -sf /Users/iuriikatkov/IdeaProjects/anki-short-story/addon/anki_short_story \
         "$HOME/Library/Application Support/Anki2/addons21/1000000001"
  ```
- **No build step.** Anki loads `__init__.py` directly. Edit the file, restart Anki, done.

## Development Setup & Dependencies

When adding dependencies, setting up a dev environment, or troubleshooting the two-Python problem (system Python vs Anki's bundled Python), read [`DEVELOPMENT.md`](DEVELOPMENT.md) first. Use `/add-dep` when adding any dependency.

## Templates & WebView

When working on templates, story dialog, congrats page, or JS injection into Anki's webview, read [`WEBVIEW_AND_TEMPLATES.md`](WEBVIEW_AND_TEMPLATES.md) first. Covers Jinja2 rendering, story generator architecture, and 4 critical JS-in-webview gotchas.

## Config Schema

When working on config structure, settings UI, or `config_migration.py`, read [`CONFIG_SCHEMA.md`](CONFIG_SCHEMA.md) first. The machine-readable schema is [`addon/anki_short_story/config.schema.json`](addon/anki_short_story/config.schema.json) (JSON Schema draft-07). Validate with `python3 scripts/dev.py config-schema`.

## Anki API source

When using any Anki API, read [`ANKI_API.md`](ANKI_API.md) first. Do **not** rely on training data for hook names or signatures — always read the installed source at `~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages`.

## GitNexus MCP

For code understanding, debugging, impact analysis, or refactoring, read [`AGENTS.md`](AGENTS.md) for GitNexus tools/resources/skills reference.

## Running tests and linter

Use `python3 scripts/dev.py check` for the full QC suite, or `/test` for the Claude Code skill version. See `TESTING.md` for the full command list.

`scripts/dev.py` auto-discovers Anki's Python. Override via `.env` file if needed.

| Task | Command |
|------|---------|
| Full QC | `python3 scripts/dev.py check` |
| Unit tests | `python3 scripts/dev.py test` |
| E2E tests | `python3 scripts/dev.py test-e2e` |
| Linter | `python3 scripts/dev.py lint` |
| Type checker | `python3 scripts/dev.py typecheck` |
| Config schema | `python3 scripts/dev.py config-schema` |

**A feature is NOT complete until e2e tests pass.** `dev.py check` runs unit tests, lint, typecheck, architecture, and Svelte tests — but does NOT run e2e tests. You must run `python3 scripts/dev.py test-e2e` separately and confirm all pass before considering any feature done.

**Available skills**: `/test` (full QC suite + coverage), `/doc-maintain` (audit docs after refactoring), `/add-dep` (add or update a dependency).

## Planning features

When planning a new feature, **specify tests before implementation**. The plan must include a complete test specification (unit, integration, and e2e) as Phase 1, with implementation as Phase 2. Write the tests first (test-first / TDD approach) — they should fail initially, then pass after implementation.

## Building a release

```bash
python scripts/release.py                # build .ankiaddon (runs checks first)
```

Output: `dist/anki-short-story-<version>.ankiaddon`. Version is read from `pyproject.toml` and must match `__init__.py.__version__`.

## Debugging

Read `DEBUGGING.md` for the full guide. Short version:

| Method | When to use |
|--------|------------|
| Anki error popup | Automatic on load crash — gives full traceback |
| `showInfo("...")` | Quick value check — shows a popup in Anki |
| `print(...)` | Launch Anki from terminal to see stdout |
| VS Code + debugpy | Full breakpoints — set `DEBUG_ANKI=1` before launch, attach in VS Code |

## Logging

Use unified logging function. Add debug logs for easier debugging. Use info logs to log communication with LLM and with Anki database.

## Code Style

- **Use types wherever possible** - Function signatures, return types, local variables
- **Functions should be self-documenting** - Avoid excessive comments
- **If logic needs a comment, extract it into a named function**
- **Docstrings for public APIs** - Document what functions do, their parameters, and return values
- **Pure functions preferred** - Easier to test, no hidden state or side effects
- **Configuration-driven** - Use config for user preferences, not hardcoded values

## IDE

Use **VS Code** for Python/add-on work (has Python extension + debugpy). IntelliJ on this machine does not have the Python plugin.

<!-- gitnexus:start -->
# GitNexus MCP

This project is indexed by GitNexus as **anki-short-story** (1795 symbols, 5487 relationships, 150 execution flows).

GitNexus provides a knowledge graph over this codebase — call chains, blast radius, execution flows, and semantic search.

## Always Start Here

For any task involving code understanding, debugging, impact analysis, or refactoring, you must:

1. **Read `gitnexus://repo/{name}/context`** — codebase overview + check index freshness
2. **Match your task to a skill below** and **read that skill file**
3. **Follow the skill's workflow and checklist**

> If step 1 warns the index is stale, run `npx gitnexus analyze` in the terminal first.

## Skills

| Task | Read this skill file |
|------|---------------------|
| Understand architecture / "How does X work?" | `.claude/skills/gitnexus/exploring/SKILL.md` |
| Blast radius / "What breaks if I change X?" | `.claude/skills/gitnexus/impact-analysis/SKILL.md` |
| Trace bugs / "Why is X failing?" | `.claude/skills/gitnexus/debugging/SKILL.md` |
| Rename / extract / split / refactor | `.claude/skills/gitnexus/refactoring/SKILL.md` |

## Tools Reference

| Tool | What it gives you |
|------|-------------------|
| `query` | Process-grouped code intelligence — execution flows related to a concept |
| `context` | 360-degree symbol view — categorized refs, processes it participates in |
| `impact` | Symbol blast radius — what breaks at depth 1/2/3 with confidence |
| `detect_changes` | Git-diff impact — what do your current changes affect |
| `rename` | Multi-file coordinated rename with confidence-tagged edits |
| `cypher` | Raw graph queries (read `gitnexus://repo/{name}/schema` first) |
| `list_repos` | Discover indexed repos |

## Resources Reference

Lightweight reads (~100-500 tokens) for navigation:

| Resource | Content |
|----------|---------|
| `gitnexus://repo/{name}/context` | Stats, staleness check |
| `gitnexus://repo/{name}/clusters` | All functional areas with cohesion scores |
| `gitnexus://repo/{name}/cluster/{clusterName}` | Area members |
| `gitnexus://repo/{name}/processes` | All execution flows |
| `gitnexus://repo/{name}/process/{processName}` | Step-by-step trace |
| `gitnexus://repo/{name}/schema` | Graph schema for Cypher |

## Graph Schema

**Nodes:** File, Function, Class, Interface, Method, Community, Process
**Edges (via CodeRelation.type):** CALLS, IMPORTS, EXTENDS, IMPLEMENTS, DEFINES, MEMBER_OF, STEP_IN_PROCESS

```cypher
MATCH (caller)-[:CodeRelation {type: 'CALLS'}]->(f:Function {name: "myFunc"})
RETURN caller.name, caller.filePath
```

<!-- gitnexus:end -->
