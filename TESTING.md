# Testing and linting

## Quick start

```bash
python3 scripts/dev.py check
python3 scripts/dev.py test-e2e
```

`check` is the fast quality gate. It runs:

- `config-schema`
- `lint`
- `typecheck`
- `security`
- `deadcode`
- `deps`
- `arch`
- Python tests in `tests/`
- UI coverage runs in both Svelte projects
- `sonar`

It does **not** run e2e. A feature is not done until `python3 scripts/dev.py test-e2e` passes too.

The hosted backend in `backend/` has its own test and build gates:

```bash
cd backend
npm run check
npm run build
```

## Main commands

```bash
python3 scripts/dev.py test              # Python unit + architecture + integration-style tests
python3 scripts/dev.py test-e2e          # real Anki runtime tests
python3 scripts/dev.py test-svelte       # settings UI Vitest suite
python3 scripts/dev.py test-story-svelte # story UI Vitest suite
python3 scripts/dev.py test-svelte-coverage       # settings UI Vitest + coverage thresholds
python3 scripts/dev.py test-story-svelte-coverage # story UI Vitest + coverage thresholds
python3 scripts/dev.py lint
python3 scripts/dev.py typecheck
python3 scripts/dev.py arch
python3 scripts/dev.py coverage
python3 scripts/dev.py sonar
python3 scripts/dev.py security
python3 scripts/dev.py deadcode
python3 scripts/dev.py deps
python3 scripts/dev.py complexity
python3 scripts/dev.py muttest
```

Hosted backend commands:

```bash
cd backend
npm run test
npm run lint
npm run typecheck
npm run check
npm run build
```

If Anki is not auto-detected, set `ANKI_PYTHON` in `.env`.

## Python test layers

### Unit and service tests

`tests/` covers the pure and orchestration-heavy parts of the add-on, including:

- card selection and extraction
- prompt assembly and validation
- story generation and tweak flows
- annotated-mode schema, validation, parsing, and link recovery
- LLM provider dispatch
- TTS dispatch
- settings command handling
- database helpers

`tests/conftest.py` injects mock `aqt` and `anki` modules so most of the suite runs without a live Anki app.

### Integration-style tests with real collection objects

Some `tests/` modules open a real temporary `anki.Collection` or exercise more of the end-to-end service flow while still staying outside the full Qt runtime. These are part of `python3 scripts/dev.py test`.

### Full e2e tests

`e2e/` starts a real Anki runtime via `aqt._run(exec=False)` and exercises:

- story dialog lifecycle and bridge behavior
- settings dialog lifecycle and navigation
- annotated mode and annotated settings
- LLM scenario flows
- prompt-variable UI flows
- card linking and tooltip behavior
- real webview interaction helpers

Run them with:

```bash
python3 scripts/dev.py test-e2e
```

Outside Anki's Python they skip automatically.
`scripts/dev.py test-e2e` now does a preflight check for a standalone Anki app
and fails early with a targeted message if one is already running. Close Anki
first, or set `ANKI_E2E_ALLOW_RUNNING_INSTANCE=1` to bypass the guard
intentionally.

## Svelte UI tests

Both UIs have separate Vitest suites.

### Settings UI

`settings_ui/tests/` covers:

- bridge helpers and async-job plumbing
- logger behavior
- shared components such as async status and note-type mapping
- tab behavior for AI services, prompt, fields, params, tweaks, TTS, and annotated mode

### Story UI

`story_ui/tests/` covers:

- bridge helpers and async jobs
- root app rendering
- card controls and card list behavior
- normal mode, Hobo Mode, and prompt display
- annotated story rendering, word tooltips, and word-highlighter utilities

Rebuild bundles after frontend changes:

```bash
python3 scripts/dev.py build
python3 scripts/dev.py build-ui
python3 scripts/dev.py build-story
```

## Hosted backend tests

`backend/` contains the hosted Next.js workspace for auth, billing, device-link sign-in, and managed OpenAI/Gemini forwarding.

Current backend coverage lives in `backend/src/**/*.test.ts` and focuses on:

- device-link lifecycle
- backend access-token and refresh-session helpers
- managed model catalog behavior
- credit accounting and token-estimation fallbacks
- provider error normalization

Run the backend suite with:

```bash
cd backend
npm run test
```

For the backend workspace, the verification gate is:

```bash
cd backend
npm run check
npm run build
```

## Architecture enforcement

Architecture boundaries are enforced by both import-linter and AST-based tests.

### Import-linter contracts

Run:

```bash
python3 scripts/dev.py arch
```

### AST rule files

`tests/test_architecture/` currently contains rule files
## Type checking and linting

### Ruff

Run:

```bash
python3 scripts/dev.py lint
```

### Mypy

Mypy is configured for gradual typing but still checks untyped function bodies.

Run:

```bash
python3 scripts/dev.py typecheck
```

## Security, dead code, dependencies, complexity

```bash
python3 scripts/dev.py security
python3 scripts/dev.py deadcode
python3 scripts/dev.py deps
python3 scripts/dev.py complexity
```

Notes:

- `bandit` skips project-specific acceptable patterns in `pyproject.toml`
- `vulture_whitelist.py` suppresses legitimate dynamic uses
- `deptry` ignores Anki runtime packages that are bundled externally
- `radon` only reports grade `C` or worse

## Coverage and mutation testing

```bash
python3 scripts/dev.py coverage
python3 scripts/dev.py muttest
```

Python coverage has an enforced floor of **84% statements** for the `tests/`
suite. The UI workspaces enforce their own Vitest coverage thresholds through
`python3 scripts/dev.py test-svelte-coverage` and
`python3 scripts/dev.py test-story-svelte-coverage`, and `check` now runs both.

`muttest` is opt-in and not part of the normal gate.

Operational notes:

- `muttest` creates a local `mutants/` workspace and reuses its cached results
  on later runs.
- If you want a fully fresh mutation run, delete `mutants/` before rerunning
  `python3 scripts/dev.py muttest`.

## SonarQube

SonarQube is still wired into the repository through [`sonar-project.properties`](/Users/iuriikatkov/IdeaProjects/anki-short-story/sonar-project.properties) and `python3 scripts/dev.py sonar`.

Run:

```bash
python3 scripts/dev.py sonar
```

What it does:

- runs Python tests with `--cov --cov-report=xml`
- generates `coverage.xml` at the repo root
- invokes `sonar-scanner` with `SONAR_TOKEN`

Prerequisites:

- a local SonarQube server at `http://localhost:9000`
- `sonar-scanner` installed, for example `brew install sonar-scanner`
- `SONAR_TOKEN` set in your shell or `.env`

Operational notes:

- `python3 scripts/dev.py check` includes the `sonar` step, so local full QC
  will fail until SonarQube is running and reachable.
- If SonarScanner reports a corrupted plugin cache or `zip END header not
  found`, clear the local cache and rerun:

```bash
rm -rf ~/.sonar/cache
python3 scripts/dev.py sonar
```

- Recent Homebrew `sonar-scanner` releases provision their own JRE, so a
  separate system Java install is not always required.

Current project settings:

- host: `http://localhost:9000`
- project key: `anki-short-story`
- sources: `addon/anki_short_story`
- tests: `tests`
- coverage report: `coverage.xml`
- vendor/cache exclusions are configured in `sonar-project.properties`

`python3 scripts/dev.py check` also includes the `sonar` step, so local full QC will fail if SonarQube is required but not available.

## Adding tests

When adding or changing behavior:

1. add or update Python tests in `tests/`
2. add or update Vitest coverage if the behavior lives in `settings_ui/` or `story_ui/`
3. add or update backend tests in `backend/src/**/*.test.ts` if the behavior lives in the hosted backend
4. add e2e coverage for user-visible add-on flows, especially dialog, bridge, annotated-mode, or Anki-runtime interactions
5. run the narrowest relevant suites while iterating
6. finish with the relevant gates:
   `python3 scripts/dev.py check` and `python3 scripts/dev.py test-e2e` for add-on changes
   `cd backend && npm run check` and `cd backend && npm run build` for backend changes

Quality bar:

- interaction bugs need interaction tests, not just callback smoke tests
- coverage is necessary but insufficient on its own
- mutation testing is a targeted blind-spot detector, not a routine default gate
- the e2e suite must be runnable before calling a feature complete
