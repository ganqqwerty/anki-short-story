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

**A feature is NOT complete until `python3 scripts/dev.py test-e2e` passes.** `dev.py check` runs unit tests, lint, typecheck, architecture, and Svelte tests, but it does **not** run e2e tests. Run `python3 scripts/dev.py test-e2e` separately and confirm it passes before considering any feature done.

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

This project is indexed by GitNexus as **anki-short-story** (2673 symbols, 7204 relationships, 223 execution flows). Use the GitNexus MCP tools to understand code, assess impact, and navigate safely.

> If any GitNexus tool warns the index is stale, run `npx gitnexus analyze` in terminal first.

## Always Do

- **MUST run impact analysis before editing any symbol.** Before modifying a function, class, or method, run `gitnexus_impact({target: "symbolName", direction: "upstream"})` and report the blast radius (direct callers, affected processes, risk level) to the user.
- **MUST run `gitnexus_detect_changes()` before committing** to verify your changes only affect expected symbols and execution flows.
- **MUST warn the user** if impact analysis returns HIGH or CRITICAL risk before proceeding with edits.
- When exploring unfamiliar code, use `gitnexus_query({query: "concept"})` to find execution flows instead of grepping. It returns process-grouped results ranked by relevance.
- When you need full context on a specific symbol — callers, callees, which execution flows it participates in — use `gitnexus_context({name: "symbolName"})`.

## When Debugging

1. `gitnexus_query({query: "<error or symptom>"})` — find execution flows related to the issue
2. `gitnexus_context({name: "<suspect function>"})` — see all callers, callees, and process participation
3. `READ gitnexus://repo/anki-short-story/process/{processName}` — trace the full execution flow step by step
4. For regressions: `gitnexus_detect_changes({scope: "compare", base_ref: "main"})` — see what your branch changed

## When Refactoring

- **Renaming**: MUST use `gitnexus_rename({symbol_name: "old", new_name: "new", dry_run: true})` first. Review the preview — graph edits are safe, text_search edits need manual review. Then run with `dry_run: false`.
- **Extracting/Splitting**: MUST run `gitnexus_context({name: "target"})` to see all incoming/outgoing refs, then `gitnexus_impact({target: "target", direction: "upstream"})` to find all external callers before moving code.
- After any refactor: run `gitnexus_detect_changes({scope: "all"})` to verify only expected files changed.

## Never Do

- NEVER edit a function, class, or method without first running `gitnexus_impact` on it.
- NEVER ignore HIGH or CRITICAL risk warnings from impact analysis.
- NEVER rename symbols with find-and-replace — use `gitnexus_rename` which understands the call graph.
- NEVER commit changes without running `gitnexus_detect_changes()` to check affected scope.

## Tools Quick Reference

| Tool | When to use | Command |
|------|-------------|---------|
| `query` | Find code by concept | `gitnexus_query({query: "auth validation"})` |
| `context` | 360-degree view of one symbol | `gitnexus_context({name: "validateUser"})` |
| `impact` | Blast radius before editing | `gitnexus_impact({target: "X", direction: "upstream"})` |
| `detect_changes` | Pre-commit scope check | `gitnexus_detect_changes({scope: "staged"})` |
| `rename` | Safe multi-file rename | `gitnexus_rename({symbol_name: "old", new_name: "new", dry_run: true})` |
| `cypher` | Custom graph queries | `gitnexus_cypher({query: "MATCH ..."})` |

## Impact Risk Levels

| Depth | Meaning | Action |
|-------|---------|--------|
| d=1 | WILL BREAK — direct callers/importers | MUST update these |
| d=2 | LIKELY AFFECTED — indirect deps | Should test |
| d=3 | MAY NEED TESTING — transitive | Test if critical path |

## Resources

| Resource | Use for |
|----------|---------|
| `gitnexus://repo/anki-short-story/context` | Codebase overview, check index freshness |
| `gitnexus://repo/anki-short-story/clusters` | All functional areas |
| `gitnexus://repo/anki-short-story/processes` | All execution flows |
| `gitnexus://repo/anki-short-story/process/{name}` | Step-by-step execution trace |

## Self-Check Before Finishing

Before completing any code modification task, verify:
1. `gitnexus_impact` was run for all modified symbols
2. No HIGH/CRITICAL risk warnings were ignored
3. `gitnexus_detect_changes()` confirms changes match expected scope
4. All d=1 (WILL BREAK) dependents were updated

## Keeping the Index Fresh

After committing code changes, the GitNexus index becomes stale. Re-run analyze to update it:

```bash
npx gitnexus analyze
```

If the index previously included embeddings, preserve them by adding `--embeddings`:

```bash
npx gitnexus analyze --embeddings
```

To check whether embeddings exist, inspect `.gitnexus/meta.json` — the `stats.embeddings` field shows the count (0 means no embeddings). **Running analyze without `--embeddings` will delete any previously generated embeddings.**

> Claude Code users: A PostToolUse hook handles this automatically after `git commit` and `git merge`.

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
