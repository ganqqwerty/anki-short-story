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

### Mandatory GitNexus usage

1. **Before editing any function/class/module**, MUST run GitNexus `impact` on the symbol and summarize the blast radius. This ensures you understand what callers, dependents, and execution flows will be affected before making changes.
2. **Before finishing a refactoring/exploration task**, MUST run GitNexus `detect_changes` and summarize whether the changed symbols match the expected scope. If unexpected symbols appear in the impact report, investigate before declaring the task complete.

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

**A feature is NOT complete until you ran e2e tests and all of them pass.** `dev.py check` runs unit tests, lint, typecheck, architecture, and Svelte tests — but does NOT run e2e tests. You must run `python3 scripts/dev.py test-e2e` separately and confirm all pass before considering any feature done. working e2e test is one of the core criteria for completeness. 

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
# GitNexus — Code Intelligence

This project is indexed by GitNexus as **anki-short-story** (3512 symbols, 10538 relationships, 299 execution flows). Use the GitNexus MCP tools to understand code, assess impact, and navigate safely.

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
