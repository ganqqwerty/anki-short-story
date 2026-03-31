# Annotated Mode — Stage 3 — Card Linking

## Goal

Make annotated mode card-aware in a deterministic, backend-authoritative way.

## Deliverable

Annotated stories can identify which rendered tokens come from the selected Anki cards. Card-derived tokens are visually distinct, their tooltip gets the card tab, and `Go to card` opens the backend-resolved card.

## Scope

- Preserve `card_id` on token data when the model can provide it.
- Add backend resolution helpers that combine:
  - preserved `card_id`,
  - normalized card data,
  - token `lemma`,
  - visible card order.
- Ensure the frontend only consumes resolved link metadata.
- Add the card tab to the tooltip for card-derived tokens.
- Implement visible-order tie-breaking for ambiguous matches.
- Remove any remaining frontend ownership of card selection logic.

## Out Of Scope

- Group-aware matching and highlighting.
- Language-specific matching beyond what is needed for single-token card matches.
- LLM-based prompt validator.
- Tweak/TTS/retry hardening.

## Expected Code Areas

- new backend helper module for card-link resolution
- `addon/anki_short_story/story_service.py`
- `addon/anki_short_story/story_dialog_commands.py`
- `addon/anki_short_story/story_initial_state.py`
- `story_ui/src/lib/types.ts`
- annotated story Svelte components
- tooltip component
- bridge/browser interaction helpers

## Work Plan

1. Define the backend-resolved token shape the frontend will receive.
2. Add a normalization and matching helper for single-token matches.
3. Trust model-provided `card_id` when it matches the selected visible cards.
4. Recover links when the model omits `card_id` but lemma plus card data is enough.
5. Resolve collisions by visible card order only.
6. Add visual styling for card-derived tokens.
7. Add tooltip card tab:
   - card definition,
   - example sentence,
   - go-to-card action.
8. Ensure the frontend never performs fallback card choice on its own.

## Test Plan

### E2E

- `E2E-8`
- `E2E-9`
- `E2E-11`
- `E2E-13`
- `E2E-20`

### Unit / Integration

- preserved `card_id` wins when valid,
- invalid `card_id` does not escape backend validation,
- lemma-based recovery works for inflected single-token realizations,
- visible-order tie-breaking is deterministic,
- unresolved tokens stay regular tokens without card UI.

### Svelte

- card-derived tooltip shows the extra tab,
- `Go to card` invokes the expected browser action,
- regular tokens do not show the card tab.

## Exit Criteria

- Card linking is deterministic and backend-owned.
- Card tokens are visually distinct and navigable.
- No part of card choice logic is left in Svelte.

## Risks

- If backend token shape is not stable here, Stage 4 group semantics will become harder than necessary.

