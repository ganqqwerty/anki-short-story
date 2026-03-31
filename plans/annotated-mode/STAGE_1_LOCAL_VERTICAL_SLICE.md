# Annotated Mode — Stage 1 — Local Vertical Slice

## Goal

Establish a strict structured-output contract and prove the full annotated pipeline end to end using the existing `local` provider and e2e harness.

This stage is a dev/QA milestone first. It does not need full production-provider rollout yet.

## Deliverable

With the `local` provider, the app can:
- request structured output,
- parse and validate the strict annotated schema,
- reconstruct plain text from tokens,
- pass structured data to the story UI,
- render a basic annotated story view from structured paragraphs, sentences, and tokens,
- fall back per sentence if reconstruction fails.

## Scope

- Create the shared Python schema constant with `additionalProperties: false` on every object.
- Add local structured-output request plumbing in the LLM layer.
- Add Python parsing and validation helpers for annotated responses.
- Add plain-text reconstruction helpers for story text and TTS reuse.
- Extend the story UI state and result payloads to support `{ story_data, story_text, annotated }`.
- Render structured paragraphs, sentences, and tokens in Svelte without using model-supplied HTML.
- Implement sentence-level translation control.
- Implement per-sentence degraded rendering when reconstruction does not match `original`.
- Keep plain mode working exactly as today.

## Out Of Scope

- OpenAI and Gemini rollout.
- Dedicated annotated settings tab and provider capability UX.
- Card-aware linking and card tooltip tab.
- Group-aware highlighting and language-specific matching.
- Tweak/TTS/validator/retry hardening beyond what is required for the local vertical slice.

## Expected Code Areas

- `addon/anki_short_story/llm.py`
- `addon/anki_short_story/story_service.py`
- `addon/anki_short_story/story_dialog_commands.py`
- `addon/anki_short_story/story_initial_state.py`
- `story_ui/src/lib/types.ts`
- `story_ui/src/components/NormalMode.svelte`
- `story_ui/src/components/StoryResult.svelte`
- new Python helper modules for schema and parsing
- new Svelte components for annotated sentence and token rendering
- `e2e/local_llm_server.py`
- `e2e/test_llm_scenarios.py`

## Work Plan

1. Add a shared strict annotated schema constant in Python.
2. Extend the local provider path so it can accept structured-output parameters and return deterministic structured fixtures during tests.
3. Add Python helpers to:
   - strip fences if needed,
   - parse JSON,
   - validate against the strict schema,
   - reconstruct plain text,
   - mark sentences as interactive or degraded.
4. Extend service-layer return types so annotated mode returns structured data plus reconstructed plain text.
5. Extend story-dialog async payloads so the frontend receives structured results instead of only `storyHtml`.
6. Update the story UI types and components to support a structured rendering branch.
7. Add sentence translation popovers and degraded-sentence indicators.
8. Keep plain mode untouched and make the render branch explicit.

## Test Plan

### E2E

- `E2E-6`
- `E2E-7`
- `E2E-10`
- `E2E-16`

### Unit / Integration

- schema validation accepts valid payloads and rejects extra properties,
- reconstruction helper preserves paragraph breaks,
- per-sentence fallback only degrades the failing sentence,
- local structured request formatting is stable.

### Svelte

- structured story renders paragraphs and tokens,
- sentence translation control opens and closes correctly,
- degraded sentence uses plain `original` text while neighbors stay interactive.

## Exit Criteria

- Local end-to-end annotated generation works with no raw model HTML dependency.
- The UI can render `story_data` and plain mode still renders `story`.
- The parsing path is strict and deterministic.
- Stage 1 tests pass and the stage leaves no ambiguity about the backend contract for later stages.

## Risks

- The strict schema may reveal provider quirks early. That is good, but it will make mocked fixtures and local fixtures more verbose.
- If reconstruction rules are fuzzy now, later stages will build on unstable text contracts.

