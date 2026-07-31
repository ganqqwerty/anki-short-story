# AGENTS.md

This is the canonical repository instructions document. [`CLAUDE.md`](CLAUDE.md) should point here instead of duplicating guidance.

## Project Overview

Anki desktop add-on. Add-ons are written in Python and live in `addon/`. Each subdirectory under `addon/` is one add-on. This repository also contains a separate hosted backend workspace in `backend/` for managed authentication, billing, and LLM forwarding. Remote: https://github.com/ganqqwerty/anki-short-story.git

## Workflow Helpers

Use the same repo workflows in either tool:

| Workflow | Claude Code | Codex |
|----------|-------------|-------|
| Documentation maintenance | `/doc-maintain` | `$doc-maintain` |
| Full QC suite | `/test` | `$test` |
| Dependency changes | `/add-dep` | `$add-dep` |

## Documentation Maintenance

After any major refactoring, adding/removing/renaming modules, changing config schema, adding hooks, changing layer architecture, or completing a migration phase, run `/doc-maintain` in Claude Code or use the `$doc-maintain` Codex skill to audit and update documentation.

## Documentation Entry Point

Start here for every task. `AGENTS.md` is the required entry point; the files below are the required follow-up reads based on the task area.

Before coding:

- Read the relevant linked docs from this table before making changes.
- If a task spans multiple areas, read every matching document.
- If you change code in a way that makes any linked doc stale, update that doc in the same task.

| Task area | Required docs to open from here | Use for |
|-----------|----------------------------------|---------|
| First-pass repo orientation | [`README.md`](README.md), [`ARCHITECTURE.md`](ARCHITECTURE.md) | Product surface, runtime flow, module boundaries |
| Dependency or environment work | [`DEVELOPMENT.md`](DEVELOPMENT.md), [`TESTING.md`](TESTING.md) | Two-Python setup, vendoring, install/setup flow, validation commands |
| Prompt templates, story dialog, settings webview, JS bridge | [`WEBVIEW_AND_TEMPLATES.md`](WEBVIEW_AND_TEMPLATES.md), [`ARCHITECTURE.md`](ARCHITECTURE.md) | Svelte bundle layout, bridge contracts, prompt/template behavior |
| Config or settings changes | [`CONFIG_SCHEMA.md`](CONFIG_SCHEMA.md), [`ARCHITECTURE.md`](ARCHITECTURE.md) | Persisted config shape, invariants, settings/runtime config flow |
| Anki hook/API usage | [`ANKI_API.md`](ANKI_API.md), [`ARCHITECTURE.md`](ARCHITECTURE.md) | Hook signatures, `mw` usage, collection access patterns |
| Python/unit/architecture checks | [`TESTING.md`](TESTING.md) | QC commands, suite boundaries, architecture enforcement |
| Real runtime / UI / Qt verification | [`E2E_TESTING.md`](E2E_TESTING.md), [`TESTING.md`](TESTING.md) | Real Anki runtime tests and when they are required |
| Debugging or reproducing bugs | [`DEBUGGING.md`](DEBUGGING.md), [`ANKI_API.md`](ANKI_API.md) | Launch/attach workflow, log collection, runtime inspection |
| Documentation updates after refactors | [`README.md`](README.md), [`ARCHITECTURE.md`](ARCHITECTURE.md), [`CONFIG_SCHEMA.md`](CONFIG_SCHEMA.md), [`WEBVIEW_AND_TEMPLATES.md`](WEBVIEW_AND_TEMPLATES.md), [`DEVELOPMENT.md`](DEVELOPMENT.md), [`TESTING.md`](TESTING.md), [`E2E_TESTING.md`](E2E_TESTING.md), [`ANKI_API.md`](ANKI_API.md), [`DEBUGGING.md`](DEBUGGING.md) | Full doc sync after structural changes |

## Layout

| Directory | Contents |
|-----------|----------|
| `addon/anki_short_story/` | The add-on package (Python source) |
| `addon/anki_short_story/settings/` | Settings dialog package (QDialog shell + Svelte bridge) |
| `addon/anki_short_story/settings/auto_mapping/` | LLM-based automatic field mapping |
| `addon/anki_short_story/templates/` | Svelte build output (settings + story bundles) |
| `addon/anki_short_story/vendor/` | Bundled dependencies (Jinja2, MarkupSafe) |
| `tests/` | Unit + architecture tests |
| `tests/test_architecture/` | Architecture boundary enforcement |
| `e2e/` | End-to-end tests (real Qt widgets, real Anki runtime) |
| `scripts/` | `dev.py` (task runner), `release.py` (build `.ankiaddon`) |
| `settings_ui/` | Svelte 5 + TypeScript source for settings UI |
| `story_ui/` | Svelte 5 + TypeScript source for story dialog UI |
| `backend/` | Next.js + TypeScript hosted app for auth, billing, device linking, and managed OpenAI/Gemini forwarding |
| `.claude/commands/` | Claude Code workflow commands |
| `.codex/skills/` | Repo-local Codex skills mirroring shared workflows |

## Key Facts

- Anki desktop add-ons are **Python**. The IntelliJ `.idea/` config is a leftover from project init.
- Anki on this machine is version **25.09** (uv-based launcher) and uses **Python 3.13.5**.
- Add-ons directory: `~/Library/Application Support/Anki2/addons21/`
- Each add-on is symlinked from `addons21/<numeric-id>` into `addon/<name>/` in this repo. The symlink for `anki_short_story` already exists at id `1000000001`.
- To re-symlink after a fresh clone:

```bash
ln -sf /Users/iuriikatkov/IdeaProjects/anki-short-story/addon/anki_short_story \
       "$HOME/Library/Application Support/Anki2/addons21/1000000001"
```

- **No build step for the Python add-on runtime.** Anki loads `__init__.py` directly. Edit the file, restart Anki, done.
- The hosted backend in `backend/` has its own Node.js build and test workflow.

## Development Setup & Dependencies

When adding dependencies, setting up a dev environment, or troubleshooting the two-Python problem (system Python vs Anki's bundled Python), read [`DEVELOPMENT.md`](DEVELOPMENT.md) first. For command coverage and validation steps, also read [`TESTING.md`](TESTING.md). Use `/add-dep` in Claude Code or the `$add-dep` Codex skill when adding or updating any dependency.

## Templates & WebView

When working on templates, story dialog, congrats page, or JS injection into Anki's webview, read [`WEBVIEW_AND_TEMPLATES.md`](WEBVIEW_AND_TEMPLATES.md) first. For the surrounding runtime/module boundaries, also read [`ARCHITECTURE.md`](ARCHITECTURE.md).

## Config Schema

When working on config structure or the settings UI, read [`CONFIG_SCHEMA.md`](CONFIG_SCHEMA.md) first. For how config participates in runtime flow, also read [`ARCHITECTURE.md`](ARCHITECTURE.md). The machine-readable schema is [`addon/anki_short_story/config.schema.json`](addon/anki_short_story/config.schema.json) (JSON Schema draft-07). Validate with `python3 scripts/dev.py config-schema`.

## Anki API Source

When using any Anki API, read [`ANKI_API.md`](ANKI_API.md) first. For where that API fits in this add-on, also read [`ARCHITECTURE.md`](ARCHITECTURE.md). Do **not** rely on training data for hook names or signatures. Always read the installed source at `~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages`.

## Running Tests And Linter

Use `python3 scripts/dev.py check` for the full QC suite, `/test` in Claude Code, or the `$test` Codex skill. See [`TESTING.md`](TESTING.md) for the full command list.

`scripts/dev.py` auto-discovers Anki's Python. Override via `.env` if needed.

| Task | Command |
|------|---------|
| Full QC | `python3 scripts/dev.py check` |
| Unit tests | `python3 scripts/dev.py test` |
| E2E tests | `python3 scripts/dev.py test-e2e` |
| Linter | `python3 scripts/dev.py lint` |
| Type checker | `python3 scripts/dev.py typecheck` |
| Config schema | `python3 scripts/dev.py config-schema` |

`python3 scripts/dev.py check` now includes UI coverage runs for both Svelte
projects. `python3 scripts/dev.py test-e2e` fails early if a standalone Anki
app is already running, because the e2e suite needs a fresh runtime.

**A feature is NOT complete until `python3 scripts/dev.py test-e2e` passes.** `dev.py check` runs unit tests, lint, typecheck, architecture, Python coverage, and UI coverage, but it does **not** run e2e tests. Run `python3 scripts/dev.py test-e2e` separately and confirm it passes before considering any feature done.

For hosted backend changes, also run:

```bash
cd backend
npm run check
npm run build
```

For real-runtime Qt/webview expectations and fixture layout, read [`E2E_TESTING.md`](E2E_TESTING.md).

## Planning Features

When planning a new feature, specify tests before implementation. The plan should include a complete test specification (unit, integration, and e2e) as Phase 1, with implementation as Phase 2. Prefer a test-first / TDD approach when practical.

## Building A Release

```bash
python scripts/release.py
```

This builds `dist/anki-short-story-<version>.ankiaddon` and runs checks first. Version is read from `pyproject.toml` and must match `__init__.py.__version__`.

## Debugging

Read [`DEBUGGING.md`](DEBUGGING.md) for the full guide. Short version:

| Method | When to use |
|--------|-------------|
| Anki error popup | Automatic on load crash; gives full traceback |
| `showInfo("...")` | Quick value check; shows a popup in Anki |
| `print(...)` | Launch Anki from terminal to see stdout |
| VS Code + debugpy | Full breakpoints; set `DEBUG_ANKI=1` before launch, then attach |

## Logging

Use the unified logging function. Add debug logs to make debugging easier. Use info logs for communication with the LLM and with the Anki database.

## Code Style

- **Use types wherever possible**: function signatures, return types, and local variables
- **Functions should be self-documenting**: avoid excessive comments
- **If logic needs a comment, extract it into a named function**
- **Docstrings for public APIs**: document what functions do, their parameters, and return values
- **Pure functions preferred**: easier to test, no hidden state or side effects
- **Configuration-driven**: use config for user preferences, not hardcoded values

<!-- gitnexus:start -->
# GitNexus — Code Intelligence

This project is indexed by GitNexus as **anki-short-story** (3515 symbols, 7075 relationships, 280 execution flows). Use the GitNexus MCP tools to understand code, assess impact, and navigate safely.

> Index stale? Run `node .gitnexus/run.cjs analyze` from the project root — it auto-selects an available runner. No `.gitnexus/run.cjs` yet? `npx gitnexus analyze` (npm 11 crash → `npm i -g gitnexus`; #1939).

## Always Do

- **MUST run impact analysis before editing any symbol.** Before modifying a function, class, or method, run `impact({target: "symbolName", direction: "upstream"})` and report the blast radius (direct callers, affected processes, risk level) to the user.
- **MUST run `detect_changes()` before committing** to verify your changes only affect expected symbols and execution flows. For regression review, compare against the default branch: `detect_changes({scope: "compare", base_ref: "main"})`.
- **MUST warn the user** if impact analysis returns HIGH or CRITICAL risk before proceeding with edits.
- When exploring unfamiliar code, use `query({search_query: "concept"})` to find execution flows instead of grepping. It returns process-grouped results ranked by relevance.
- When you need full context on a specific symbol — callers, callees, which execution flows it participates in — use `context({name: "symbolName"})`.
- For security review, `explain({target: "fileOrSymbol"})` lists taint findings (source→sink flows; needs `analyze --pdg`).

## Never Do

- NEVER edit a function, class, or method without first running `impact` on it.
- NEVER ignore HIGH or CRITICAL risk warnings from impact analysis.
- NEVER rename symbols with find-and-replace — use `rename` which understands the call graph.
- NEVER commit changes without running `detect_changes()` to check affected scope.

## Resources

| Resource | Use for |
|----------|---------|
| `gitnexus://repo/anki-short-story/context` | Codebase overview, check index freshness |
| `gitnexus://repo/anki-short-story/clusters` | All functional areas |
| `gitnexus://repo/anki-short-story/processes` | All execution flows |
| `gitnexus://repo/anki-short-story/process/{name}` | Step-by-step execution trace |

## CLI

| Task | Read this skill file |
|------|---------------------|
| Understand architecture / "How does X work?" | `.claude/skills/gitnexus/gitnexus-exploring/SKILL.md` |
| Blast radius / "What breaks if I change X?" | `.claude/skills/gitnexus/gitnexus-impact-analysis/SKILL.md` |
| Trace bugs / "Why is X failing?" | `.claude/skills/gitnexus/gitnexus-debugging/SKILL.md` |
| Rename / extract / split / refactor | `.claude/skills/gitnexus/gitnexus-refactoring/SKILL.md` |
| Tools, resources, schema reference | `.claude/skills/gitnexus/gitnexus-guide/SKILL.md` |
| Index, status, clean, wiki CLI commands | `.claude/skills/gitnexus/gitnexus-cli/SKILL.md` |

<!-- gitnexus:end -->

## Commit Messages

- Write a short imperative subject line that states what the commit does.
- Keep the subject focused and specific. Avoid vague messages like `fix stuff` or `updates`.
- Separate the subject from the body with a blank line when more detail is needed.
- Use the body to explain important context, tradeoffs, migrations, or follow-up work.
- Explain the scope in terms of user-facing behavior or system impact, not just file-by-file edits.
- **MUST explain the why in the detailed commit message.** Make the reason for the change explicit, especially when the code alone does not make the motivation obvious.
