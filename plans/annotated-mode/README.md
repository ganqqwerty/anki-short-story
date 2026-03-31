# Annotated Mode — Staged Delivery Plan

This directory breaks the annotated-mode feature into deliverable stages.

The stages are intentionally vertical:
- each stage has a concrete outcome,
- each stage lists the code areas it is expected to touch,
- each stage maps back to acceptance tests from `STRUCTURED_OUTPUT_REQUIREMENTS.md`.

## Planning Principles

- `target_language` replaces the legacy prompt-level `Language` variable.
- `clickable_words_in_story` disappears; users choose plain mode or annotated mode.
- Token and group to card resolution is backend-authoritative.
- If multiple cards still match after recovery, the backend uses visible card order.
- The structured schema is strict: `additionalProperties: false` everywhere.
- `target_word` is treated as the intended lemma/dictionary form, but the backend must not assume it is perfectly normalized.
- When the model realizes a selected Anki card word, it should preserve the source `card_id` on the corresponding token or tokens.
- Korean, Hindi, and Russian stay in v1, but language-specific handling must remain encapsulated and testable.

## Stage Sequence

| Stage | Document | Outcome |
|------|----------|---------|
| 1 | `STAGE_1_LOCAL_VERTICAL_SLICE.md` | QA/dev-only local vertical slice: strict schema, local structured generation, parsed payloads, and basic structured rendering path exist end to end. |
| 2 | `STAGE_2_SETTINGS_AND_PROVIDER_ROLLOUT.md` | User-facing settings and provider rollout: dedicated annotated tab, config changes, provider capability gating, and OpenAI/Gemini support land. |
| 3 | `STAGE_3_CARD_LINKING.md` | Card-aware reader: backend-resolved token links, card tooltip tab, visible-order tie-breaking, and browser navigation are complete. |
| 4 | `STAGE_4_GROUPS_AND_LANGUAGE_HARDENING.md` | Group-aware semantics and allowlist-language hardening: separable verbs, multi-word expressions, and high-risk language handling are complete. |
| 5 | `STAGE_5_CONVERSATION_TTS_VALIDATION_AND_RESILIENCE.md` | Conversation, TTS, validator, retries, fallback behavior, and release hardening are complete. |

## Recommended Execution Rule

Do not start the next stage until the current stage has:
- code merged,
- tests for that stage green,
- docs synced where the implementation changed the public contract.

## Test Mapping Summary

| Area | Primary Stage |
|------|---------------|
| Local structured pipeline | Stage 1 |
| Settings tab and provider gating | Stage 2 |
| Card tooltip and deterministic linking | Stage 3 |
| Groups and language-aware matching | Stage 4 |
| Tweaks, TTS, prompt validator, retries, truncation, fallback | Stage 5 |

