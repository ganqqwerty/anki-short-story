# Annotated Mode — Stage 2 — Settings And Provider Rollout

## Goal

Turn the local vertical slice into a user-facing feature for supported providers by adding the full settings/config surface and provider capability gating.

## Deliverable

Users can configure annotated mode from a dedicated settings tab. OpenAI, Gemini, and Local participate in the structured-output path. Unsupported providers disable annotated mode in-session with the required inline messaging and persistence behavior.

## Scope

- Add config keys:
  - `annotated_mode`
  - `target_language`
  - `translation_language`
  - `tooltip_trigger`
- Remove the old `clickable_words_in_story` setting from config, settings UI, and story initial state.
- Make `target_language` the authoritative prompt input and remove dependency on the legacy prompt-level `Language` variable.
- Add provider metadata flag `supports_structured_output`.
- Add the new dedicated annotated settings tab.
- Implement in-session provider-switch behavior and persistence semantics.
- Roll out structured-output transport for OpenAI and Gemini.
- Ensure the story window rerenders correctly after Settings closes with changed annotated settings.

## Out Of Scope

- Card-aware linking.
- Group-aware semantics and language-specific matching.
- LLM-based prompt validator.
- Tweak/TTS/retry hardening.

## Expected Code Areas

- `addon/anki_short_story/config.json`
- `addon/anki_short_story/config.schema.json`
- `addon/anki_short_story/settings/initial_state.py`
- `addon/anki_short_story/settings/commands.py`
- `settings_ui/src/lib/types.ts`
- `settings_ui/src/App.svelte`
- new Svelte tab component for annotated mode
- `addon/anki_short_story/llm.py`
- `addon/anki_short_story/story_dialog.py`
- `addon/anki_short_story/story_initial_state.py`

## Work Plan

1. Add the new config fields and remove `clickable_words_in_story`.
2. Extend settings initial state with provider structured-output capability metadata.
3. Add the dedicated annotated settings tab and wire it into the six-tab app, making it seven tabs.
4. Implement provider-switch side effects:
   - in-session disable and uncheck,
   - inline notification,
   - re-enable when switching back to a supported provider,
   - only persist on `OK`.
5. Inject `target_language` and `translation_language` as top-level prompt render variables.
6. Implement OpenAI structured-output request formatting.
7. Implement Gemini structured-output request formatting.
8. Verify story-window settings reopen/rerender behavior against the new annotated fields.

## Test Plan

### E2E

- `E2E-1`
- `E2E-2`
- `E2E-3`
- `E2E-4`
- `E2E-5`
- `E2E-18`
- `E2E-22`

### Unit / Integration

- config schema accepts the new fields and rejects removed or unknown shape,
- provider metadata exposes `supports_structured_output`,
- prompt render context includes `target_language` and excludes legacy `Language`,
- OpenAI request contains strict response-format schema,
- Gemini request contains strict response schema and mime type.

### Svelte

- annotated settings tab can edit all new fields,
- unsupported providers disable the toggle and show the message,
- the removed clickable-words setting is gone from settings UI.

## Exit Criteria

- Annotated mode is fully configurable from Settings.
- OpenAI, Gemini, and Local can all enter the structured-output path.
- Unsupported providers cannot leave annotated mode enabled.
- The story window reload behavior remains intact after settings changes.

## Risks

- The current shipped default prompt conflicts with annotated mode because it asks for clickable HTML. Stage 2 should either update the default prompt or make the incompatibility explicit in UX until Stage 5 validator work lands.

