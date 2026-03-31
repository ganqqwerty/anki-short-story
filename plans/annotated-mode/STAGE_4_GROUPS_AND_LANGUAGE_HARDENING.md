# Annotated Mode — Stage 4 — Groups And Language Hardening

## Goal

Support grouped realizations such as separable verbs and multi-word expressions, while hardening the matching layer for the v1 allowlist languages.

## Deliverable

Group-aware tokens highlight together, grouped tooltip content works, grouped card-link recovery is backend-authoritative, and the matching layer is encapsulated well enough to support the allowed v1 languages without rewriting the UI.

## Scope

- Add group-aware token resolution and rendering.
- Highlight all members of a group together on hover and in tooltip context.
- Support grouped card-link recovery using:
  - `groups[].phrase`,
  - shared or recoverable `card_id`,
  - normalized card data,
  - visible card order.
- Build a language-aware helper layer so German-specific logic is not baked into generic UI code.
- Add targeted hardening for Korean, Hindi, and Russian.

## Out Of Scope

- Tweak/TTS/retry hardening.
- LLM-based prompt validator.
- Provider rollout and settings work already completed earlier.

## Expected Code Areas

- backend card/group matching helper modules
- structured-story normalization helpers
- annotated story Svelte components
- hover/highlight state management in the story UI
- tests for allowlist language behavior

## Work Plan

1. Add backend group-resolution logic for separable verbs and multi-word expressions.
2. Extend the resolved frontend model so grouped tokens can be highlighted together without frontend card-choice logic.
3. Implement shared hover state and group tooltip copy.
4. Introduce language-aware helper boundaries:
   - generic normalization API,
   - German group realization helper,
   - per-language hooks for future overrides.
5. Add targeted risk coverage for:
   - Korean spacing-unit behavior,
   - Hindi normalization and postposition interactions,
   - Russian inflection and ambiguity.
6. Keep unsupported non-space-delimited languages outside the stage scope.

## Test Plan

### E2E

- `E2E-12`

### Unit / Integration

- grouped phrase recovery works when `groups[].phrase` matches card intent,
- shared `card_id` across grouped tokens is preserved when the model provides it,
- visible-order tie-breaking still applies to grouped ambiguity,
- language-aware helper boundaries can be exercised without Svelte.

### Targeted Language Tests

- Korean examples with space-delimited but morphologically dense tokens,
- Hindi examples with orthographic variation and postpositions,
- Russian examples with inflected case forms and ambiguous lemmas.

## Exit Criteria

- Group-aware behavior works in the UI and the backend remains authoritative.
- High-risk allowlist languages have explicit regression tests.
- Language-specific logic is isolated enough that future v2 language work will not require UI rewrites.

## Risks

- Korean concern: spacing units can contain grammatical material that weakens naive lemma matching.
- Hindi concern: script and normalization variance can make simple text normalization insufficient.
- Russian concern: case and inflection richness can create more ambiguous recoveries than German or English.

