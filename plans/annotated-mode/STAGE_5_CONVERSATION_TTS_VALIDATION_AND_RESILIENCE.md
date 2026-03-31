# Annotated Mode — Stage 5 — Conversation, TTS, Validation, And Resilience

## Goal

Finish the feature by aligning tweak flow, TTS, prompt validation, retries, and fallback behavior with the annotated-mode contract.

## Deliverable

Annotated mode behaves correctly across tweaks, TTS, prompt validation, retry logic, truncation, and degraded cases. At the end of this stage the feature is ready for release-quality QA.

## Scope

- Store reconstructed plain text in conversation history for tweaks.
- Re-request structured output on every annotated tweak response.
- Feed TTS reconstructed plain text with paragraph breaks preserved.
- Add the second-layer LLM-based prompt suitability validator.
- Allow prompt save even when annotated compatibility fails.
- Block annotated generation, not saving, for incompatible prompts.
- Implement retry-on-invalid-JSON and retry-on-wrong-schema.
- Finalize truncation and fallback behavior.
- Verify hobo mode remains unaffected.

## Out Of Scope

- New feature scope outside annotated mode.

## Expected Code Areas

- `addon/anki_short_story/story_service.py`
- `addon/anki_short_story/story_dialog_commands.py`
- `addon/anki_short_story/tts.py`
- `addon/anki_short_story/prompt_validator.py`
- `addon/anki_short_story/settings/commands.py`
- settings prompt-tab Svelte components
- story UI components for tweak/TTS states
- e2e local server and scenario tests

## Work Plan

1. Change annotated conversation history to store plain reconstructed story text rather than raw JSON.
2. Ensure tweak requests re-enter the structured-output path every time.
3. Route reconstructed paragraph-preserving text into TTS generation.
4. Add the LLM-based prompt compatibility validator.
5. Distinguish between:
   - save allowed,
   - annotated generation blocked.
6. Implement invalid-JSON and wrong-schema retry behavior.
7. Revisit truncation behavior and document the exact parseable minimum needed for partial success.
8. Verify hobo mode ignores annotated mode.
9. Run doc sync after implementation if contracts changed while landing the stage.

## Test Plan

### E2E

- `E2E-14`
- `E2E-15`
- `E2E-17`
- `E2E-19`
- `E2E-21`

### Unit / Integration

- reconstructed conversation text excludes structured JSON,
- tweak flow always requests structured output again,
- TTS text preserves paragraph breaks,
- validator can return compatible, warning, and incompatible outcomes,
- incompatible prompts can still be saved,
- retry logic only retries once.

### Svelte

- prompt tab shows compatibility messaging cleanly,
- tweak flow keeps working after structured responses,
- TTS controls use reconstructed text rather than raw HTML or JSON.

## Exit Criteria

- Annotated mode remains interactive after tweaks.
- TTS reads the reconstructed story text correctly.
- Prompt validation UX matches the agreed rule: save allowed, annotated generation may be blocked.
- Retry and fallback behavior are deterministic and test-covered.

## Risks

- The LLM-based validator introduces another provider-dependent path; keep it isolated from normal generation so failures are explainable.
- Truncation behavior must be handled conservatively. If parseable partial JSON is not available, fail clearly rather than fabricating state.
