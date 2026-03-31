# Annotated Mode — Requirements Draft

## 1. Feature Overview

### User perspective

Annotated mode transforms the generated story into an interactive reading tool. Every word in the story is clickable — tapping a word opens a rich tooltip showing its contextual translation, part of speech, dictionary form (lemma), and IPA pronunciation. Vocabulary card words are visually distinct (different color) and their tooltip includes an additional tab with the Anki card definition, example sentence, and a "Go to card" button.

At the end of each sentence, a small icon lets the user click to see the full sentence translation. When the story contains separable verbs (e.g., German "aufstehen" → "Er **steht** ... **auf**") or multi-word expressions, hovering over any part highlights the entire group and the tooltip shows the combined meaning.

The feature works alongside existing functionality — tweaks, TTS, and card word highlighting all continue to work. TTS reads the story text aloud, ignoring annotations. In annotated mode, TTS uses reconstructed plain text from the token stream with paragraph breaks preserved.

### How it works

Annotated mode is opt-in via Settings and only available for providers that support structured output enforcement (OpenAI, Gemini, Local). `Local` support exists for development and e2e/TDD workflows, and is implemented first so the feature can be built test-first. When enabled, the story generator instructs the LLM to return a structured JSON response instead of plain text. The JSON contains the story broken into paragraphs, sentences, and individual tokens — each annotated with translation, POS, lemma, and IPA. When a token realizes one of the selected Anki card words, the structured payload should preserve the source `card_id` so Python can resolve the link deterministically before rendering. The frontend renders the already-resolved structure as interactive Svelte components instead of raw HTML.

When Annotated mode is disabled (or when using an unsupported provider where the toggle is unavailable), the story renders as plain text with the current word-highlighting behavior.

---

## 2. User Stories

- `[US-1]` As a language learner, I click on any word in the generated story and see its contextual translation, part of speech, dictionary form, and IPA — so I can understand each word without leaving the story.

- `[US-2]` As a learner of German (or similar), when a separable verb like "aufstehen" appears as "Er **steht** um 7 Uhr **auf**", clicking either part shows me the combined verb "aufstehen — to get up" and both parts are visually highlighted in the story. Same for multi-word expressions like "ins Kino gehen."

- `[US-3]` As a learner, I click a small icon at the end of each sentence and see the tooltip with full sentence translated into my native language.

- `[US-4]` As a learner, vocabulary words from my problematic Anki cards are visually distinct (different color) from regular words. Their tooltip has an extra tab showing the Anki card definition, example sentence, and a "Go to card" button that opens the Anki browser.

- `[US-5]` As a learner, when I click a tweak button (e.g., "Shorter story"), the modified story also comes back fully annotated, so that I don't lose the interactive reading experience.

- `[US-6]` As a user, if I switch to an unsupported provider (e.g., Anthropic), the Annotated mode checkbox in Settings becomes unchecked and disabled and shows a notification message explaining that annotated mode requires a structured-output-capable provider. The toggle turns off automatically in the current settings session. I cannot enable it until I switch back to a supported provider.

- `[US-7]` As a learner, TTS still works — it reads the story text aloud, ignoring annotations and translations.

---

## 3. Config Changes

Note that no migration is needed, we are not yet released.
### New fields

| ID | Field | Type | Default | Description |
|----|-------|------|---------|-------------|
| `CFG-F1` | `target_language` | string | `""` | The authoritative language the story is written in (e.g., "German"). Mandatory when `annotated_mode` is on. |
| `CFG-F2` | `translation_language` | string | `""` | The user's native language for translations (e.g., "English", "Russian"). |
| `CFG-F3` | `annotated_mode` | boolean | `false` | Enable structured output with word/sentence annotations. |
| `CFG-F4` | `tooltip_trigger` | string | `"click"` | How word tooltips are opened: `"click"` (click on word) or `"modifier_hover"` (hold Shift + hover). |

### Modified fields

| ID | Field | Change |
|----|-------|--------|
| `CFG-M1` | `llm.max_tokens` | This remains the single output token budget setting. Annotated mode will require a higher value than plain mode, but there is no separate annotated-mode token setting. |
| `CFG-M2` | Prompt-level `Language` variable | Removed. `target_language` replaces the old prompt-level `Language` variable as the authoritative story-language input. |
| `CFG-M3` | `clickable_words_in_story` | Removed. The user chooses plain mode or annotated mode; there is no separate clickable-words toggle anymore. |

### Validation rules

- `[VAL-1]` `target_language` and `translation_language` are mandatory when `annotated_mode` is enabled. Story generation must fail fast with a user-visible error if either is missing.
- `[VAL-1a]` `target_language` is the authoritative story-language setting. Annotated mode must not depend on a separate prompt-level `Language` variable.
- `[VAL-2]` Prompt validation has two layers in annotated mode:
  `VAL-2a.` Existing Jinja/template validation.
  `VAL-2b.` A new LLM-based validation step that checks whether the prompt is suitable for reliable structured-output generation.
- `[VAL-3]` The user may keep fully custom prompts in annotated mode. The system must not forbid customization outright, but it may warn or block prompts that are too incompatible with structured output.
- `[VAL-4]` The LLM-based validator should hard-block prompts that explicitly require the model to output raw HTML, raw clickable spans, XML, a different JSON schema, Markdown-only formatting, code fences, or any wrapper format that conflicts with the annotated-mode schema.
- `[VAL-5]` The LLM-based validator should warn on prompts that strongly encourage output shapes that are still technically compatible but risky for tokenization quality, such as bullet-list stories, table-like formatting, extreme typography, or instructions to embed inline glosses/translations directly in the story text.
- `[VAL-6]` The LLM-based validator should warn if the prompt language requirement conflicts with `target_language`, references the removed prompt-level `Language` variable, or otherwise makes the target language ambiguous.
- `[VAL-7]` The user must still be able to save the prompt even if the LLM-based validator reports incompatibility.
- `[VAL-8]` The validator's output is rendered to the user as an error/warning message. Saving is allowed, but annotated generation may be blocked until the prompt is made compatible.

### Provider structured output support

Each provider has a hardcoded `supports_structured_output` flag (not user-editable) that gates whether the Annotated mode checkbox is available in Settings:

| ID | Provider | Supports structured output | Mechanism |
|----|----------|---------------------------|-----------|
| `PRV-1` | OpenAI | Yes | `response_format: {type: "json_schema"}` |
| `PRV-2` | Gemini | Yes | `responseMimeType` + `responseSchema` |
| `PRV-3` | Local | Yes | OpenAI-compatible local test server used for development/e2e/TDD |
| `PRV-4` | Grok | No | — |
| `PRV-5` | DeepSeek | No | — |
| `PRV-6` | Qwen | No | — |
| `PRV-7` | Anthropic | No | — |
| `PRV-8` | GigaChat | No | — |

- `[PRV-9]` When the user selects a provider with `supports_structured_output: false`, the Annotated mode checkbox is disabled and turns off with an inline notification: "Annotated mode requires a structured-output-capable provider."

### Annotated-Mode Language Allowlist

The v1 annotated-mode allowlist is based on the latest Duolingo global popularity ranking, filtered for languages that are space-delimited and unlikely to require the larger v2 refactor reserved for non-space-delimited languages.

| ID | Language | Popularity basis | Include in v1 | Notes |
|----|----------|------------------|---------------|-------|
| `LANG-1` | English | Duolingo 2025 global rank `#1` | Yes | Baseline high-demand language. |
| `LANG-2` | Spanish | Duolingo 2025 global rank `#2` | Yes | Requires correct handling of leading `¿` and `¡` punctuation. |
| `LANG-3` | French | Duolingo 2025 global rank `#3` | Yes | Space-delimited and low punctuation risk. |
| `LANG-4` | German | Duolingo 2025 global rank `#5` | Yes | Core target for separable-verb/group behavior. |
| `LANG-5` | Korean | Duolingo 2025 global rank `#6` | Yes | Included because it is space-delimited, but language-specific logic must stay encapsulated. |
| `LANG-6` | Italian | Duolingo 2025 global rank `#7` | Yes | Space-delimited and low punctuation risk. |
| `LANG-7` | Portuguese | Duolingo 2025 global rank `#9` | Yes | Supported as a language option distinct from Brazilian Portuguese. |
| `LANG-8` | Portuguese (Brazil) | Product variant of Portuguese | Yes | Same broad tokenization family as Portuguese, exposed as its own target language choice. |
| `LANG-9` | Hindi | Duolingo 2025 global rank `#10` | Yes | Space-delimited; keep language-specific handling encapsulated. |
| `LANG-10` | Russian | Product-required override; Duolingo 2025 second-most-popular table shows Russian in `4` countries | Yes | Included by product decision despite not being in the global top 10. |
| `LANG-X1` | Japanese | Duolingo 2025 global rank `#4` | No | Explicitly excluded from v1 because non-space-delimited support is planned for v2. |
| `LANG-X2` | Chinese | Duolingo 2025 global rank `#8` | No | Explicitly excluded from v1 because non-space-delimited support is planned for v2. |

- `[LANG-11]` The allowlist must be enforced only when `annotated_mode` is enabled. Plain mode remains unrestricted.
- `[LANG-12]` Spanish punctuation handling must respect inverted opening punctuation and spacing rules. Opening and closing punctuation are attached to the enclosed text, not separated by interior spaces.
- `[LANG-13]` Korean, Hindi, and Russian remain in v1 despite higher implementation risk. Known concerns:
  `LANG-13a.` Korean spacing units can bundle lexical and grammatical material in ways that make naive token-to-lemma assumptions brittle.
  `LANG-13b.` Hindi has script/orthographic variation and postposition behavior that can reduce the reliability of simple normalization.
  `LANG-13c.` Russian has rich inflection and case morphology, which increases ambiguity when recovering card links from surface forms.
  These languages stay in scope, so language-specific logic must remain encapsulated and heavily testable.

---

## 4. LLM Output Schema

### JSON Schema (draft-07)

This is the formal schema enforced via provider-specific mechanisms (OpenAI `response_format`, Gemini `responseSchema`). It is also described in the prompt for additional reliability.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "AnnotatedStory",
  "description": "A story with word-level and sentence-level annotations for language learners.",
  "type": "object",
  "properties": {
    "paragraphs": {
      "type": "array",
      "description": "Ordered story paragraphs.",
      "items": {
        "type": "object",
        "description": "One paragraph of the story.",
        "properties": {
          "sentences": {
            "type": "array",
            "description": "Ordered sentences inside this paragraph.",
            "items": {
              "type": "object",
              "description": "One sentence with sentence-level and token-level annotations.",
              "properties": {
                "original": {
                  "type": "string",
                  "description": "The full sentence text as it appears in the story.",
                  "examples": ["Er steht jeden Tag um 7 Uhr auf."]
                },
                "translation": {
                  "type": "string",
                  "description": "Full sentence translation into the user's native language.",
                  "examples": ["He gets up every day at 7 o'clock."]
                },
                "tokens": {
                  "type": "array",
                  "description": "Ordered tokens that reconstruct the visible sentence text.",
                  "items": {
                    "type": "object",
                    "description": "One visible token in the sentence.",
                    "properties": {
                      "word": {
                        "type": "string",
                        "description": "The token exactly as it appears in the visible text.",
                        "examples": ["steht", ".", "¿", "Bank"]
                      },
                      "translation": {
                        "type": "string",
                        "description": "Contextual translation of this token. Omit for punctuation.",
                        "examples": ["stands", "bench", "bank (financial)"]
                      },
                      "pos": {
                        "type": "string",
                        "description": "Universal POS tag.",
                        "enum": ["NOUN", "VERB", "ADJ", "ADV", "DET", "PRON", "ADP", "AUX", "CCONJ", "SCONJ", "PART", "INTJ", "NUM", "PUNCT", "SYM", "X"],
                        "examples": ["VERB", "NOUN", "PUNCT"]
                      },
                      "lemma": {
                        "type": "string",
                        "description": "Dictionary form. Omit for punctuation.",
                        "examples": ["aufstehen", "gehen", "Bank"]
                      },
                      "ipa": {
                        "type": "string",
                        "description": "IPA pronunciation. Omit for punctuation, numbers, symbols.",
                        "examples": ["/ʃteːt/", "/baŋk/"]
                      },
                      "group": {
                        "type": "integer",
                        "description": "Group ID linking tokens that form a unit (separable verbs, multi-word expressions).",
                        "examples": [1]
                      },
                      "card_id": {
                        "type": "integer",
                        "description": "Source Anki card ID when this token realizes one of the selected card words. Omit for regular tokens.",
                        "examples": [1732218412345]
                      },
                      "space_after": {
                        "type": "boolean",
                        "default": true,
                        "description": "Whether a space follows this token. Defaults to true if omitted. Set to false for tokens directly followed by punctuation, closing quotes, etc.",
                        "examples": [true, false]
                      }
                    },
                    "required": ["word", "pos"],
                    "additionalProperties": false
                  }
                },
                "groups": {
                  "type": "array",
                  "description": "Phrase/group metadata referenced by token.group IDs.",
                  "items": {
                    "type": "object",
                    "description": "One multi-token or discontinuous group inside the sentence.",
                    "properties": {
                      "id": {
                        "type": "integer",
                        "description": "Group ID matching token group fields.",
                        "examples": [1]
                      },
                      "phrase": {
                        "type": "string",
                        "description": "The combined form (e.g., 'aufstehen').",
                        "examples": ["aufstehen", "ins Kino gehen"]
                      },
                      "translation": {
                        "type": "string",
                        "description": "Translation of the combined phrase.",
                        "examples": ["to get up", "to go to the cinema"]
                      }
                    },
                    "required": ["id", "phrase", "translation"],
                    "additionalProperties": false
                  }
                }
              },
              "required": ["original", "translation", "tokens", "groups"],
              "additionalProperties": false
            }
          }
        },
        "required": ["sentences"],
        "additionalProperties": false
      }
    }
  },
  "required": ["paragraphs"],
  "additionalProperties": false
}
```

### Example: Separable verb + groups

Note: `space_after` defaults to `true` when omitted. Only tokens that should NOT be followed by a space include `"space_after": false` explicitly.

```json
{
  "paragraphs": [
    {
      "sentences": [
        {
          "original": "Er steht jeden Tag um 7 Uhr auf.",
          "translation": "He gets up every day at 7 o'clock.",
          "tokens": [
            {"word": "Er", "translation": "he", "pos": "PRON", "lemma": "er", "ipa": "/eːɐ̯/"},
            {"word": "steht", "translation": "stands", "pos": "VERB", "lemma": "aufstehen", "ipa": "/ʃteːt/", "group": 1, "card_id": 1732218412345},
            {"word": "jeden", "translation": "every", "pos": "DET", "lemma": "jeder", "ipa": "/jeːdn̩/"},
            {"word": "Tag", "translation": "day", "pos": "NOUN", "lemma": "Tag", "ipa": "/taːk/"},
            {"word": "um", "translation": "at", "pos": "ADP", "lemma": "um", "ipa": "/ʊm/"},
            {"word": "7", "translation": "7", "pos": "NUM"},
            {"word": "Uhr", "translation": "o'clock", "pos": "NOUN", "lemma": "Uhr", "ipa": "/uːɐ̯/"},
            {"word": "auf", "translation": "up", "pos": "PART", "lemma": "auf", "ipa": "/aʊ̯f/", "group": 1, "card_id": 1732218412345, "space_after": false},
            {"word": ".", "pos": "PUNCT"}
          ],
          "groups": [
            {"id": 1, "phrase": "aufstehen", "translation": "to get up"}
          ]
        }
      ]
    }
  ]
}
```

### Example: Same word, different meanings (polysemy)

When a word appears multiple times in a sentence with different meanings, each occurrence is an independent token with its own contextual translation. The LLM determines the correct meaning from context.

```json
{
  "paragraphs": [
    {
      "sentences": [
        {
          "original": "Sie ging zur Bank und setzte sich auf eine Bank.",
          "translation": "She went to the bank and sat down on a bench.",
          "tokens": [
            {"word": "Sie", "translation": "she", "pos": "PRON", "lemma": "sie", "ipa": "/ziː/"},
            {"word": "ging", "translation": "went", "pos": "VERB", "lemma": "gehen", "ipa": "/ɡɪŋ/"},
            {"word": "zur", "translation": "to the", "pos": "ADP", "lemma": "zu", "ipa": "/t͡suːɐ̯/"},
            {"word": "Bank", "translation": "bank (financial)", "pos": "NOUN", "lemma": "Bank", "ipa": "/baŋk/"},
            {"word": "und", "translation": "and", "pos": "CCONJ", "lemma": "und", "ipa": "/ʊnt/"},
            {"word": "setzte", "translation": "sat", "pos": "VERB", "lemma": "setzen", "ipa": "/ˈzɛt͡stə/", "group": 1},
            {"word": "sich", "translation": "herself", "pos": "PRON", "lemma": "sich", "ipa": "/zɪç/", "group": 1},
            {"word": "auf", "translation": "on", "pos": "ADP", "lemma": "auf", "ipa": "/aʊ̯f/"},
            {"word": "eine", "translation": "a", "pos": "DET", "lemma": "ein", "ipa": "/ˈaɪ̯nə/"},
            {"word": "Bank", "translation": "bench", "pos": "NOUN", "lemma": "Bank", "ipa": "/baŋk/", "space_after": false},
            {"word": ".", "pos": "PUNCT"}
          ],
          "groups": [
            {"id": 1, "phrase": "sich setzen", "translation": "to sit down"}
          ]
        }
      ]
    }
  ]
}
```

Note: The first "Bank" → "bank (financial)" and the second "Bank" → "bench". Each token is positional — the frontend renders them in order, so there is no ambiguity even when the same word string appears multiple times.

### Token fields

| ID | Field | Required | Description |
|----|-------|----------|-------------|
| `SCH-T1` | `word` | Yes | The word as it appears in the story text. |
| `SCH-T2` | `translation` | No | Contextual translation into `translation_language`. Omitted for punctuation. |
| `SCH-T3` | `pos` | Yes | Part of speech (Universal POS tagset: NOUN, VERB, ADJ, ADV, DET, PRON, ADP, AUX, CCONJ, SCONJ, PART, INTJ, NUM, PUNCT, SYM, X). |
| `SCH-T4` | `lemma` | No | Dictionary form. Omitted for punctuation and numbers. |
| `SCH-T5` | `ipa` | No | IPA pronunciation. Omitted for punctuation, numbers, symbols. |
| `SCH-T6` | `group` | No | Group ID linking this token to other tokens that form a unit (separable verbs, multi-word expressions). |
| `SCH-T7` | `card_id` | No | Source Anki card ID when this token realizes one of the selected story cards. For grouped realizations, all participating card-derived tokens should preserve the same `card_id`. |
| `SCH-T8` | `space_after` | No | Whether a space follows this token when reconstructing the sentence. Defaults to `true` if omitted. Set to `false` for tokens directly followed by punctuation or closing quotes. The field should be designed so future support for non-space-delimited languages can reuse it cleanly. |

### Group fields

| ID | Field | Required | Description |
|----|-------|----------|-------------|
| `SCH-G1` | `id` | Yes | Numeric ID matching token `group` fields. |
| `SCH-G2` | `phrase` | Yes | The combined form (e.g., "aufstehen", "ins Kino gehen"). |
| `SCH-G3` | `translation` | Yes | Translation of the combined phrase. |

### Design notes

- `[DN-1]` Punctuation is a separate token with `pos: "PUNCT"` and no translation/lemma/ipa.
- `[DN-2]` Group IDs are sentence-scoped (restart from 1 in each sentence).
- `[DN-3]` The `original` field on a sentence is the concatenated text — serves as a readable fallback and a reference for TTS.
- `[DN-4]` Polysemy is handled naturally: each token is a separate object with its own contextual translation, regardless of whether the same word string appears elsewhere.
- `[DN-5]` Numbers with decimals (`3.14`), abbreviations (`z.B.`), and hyphenated words (`schwarz-weiß`) must NOT be split — they remain single tokens. This is enforced via prompt instruction.
- `[DN-6]` Contractions stay as single tokens matching the visible text (e.g., `zur` stays as `"zur"`, not split into `"zu"` + `"der"`).
- `[DN-7]` Annotated mode v1 supports only the allowlist defined in `LANG-*`. Non-space-delimited languages are out of scope for v1, but language-specific logic must be encapsulated so v2 support does not require a large refactor.
- `[DN-8]` Annotated mode renders only from structured data. Raw story HTML/Markdown is not a rendering input in this mode.
- `[DN-9]` Every object in the enforced JSON schema uses `additionalProperties: false` so provider-side validation stays strict and predictable.

### Card-to-token matching

- `[MAP-1]` Card-word matching in annotated mode is **lemma/inflection-aware**, not exact-surface-only.
- `[MAP-1a]` `target_word` is treated as the intended lemma/dictionary form for a card, but the system must not assume it is perfectly normalized.
- `[MAP-1b]` When the model outputs a word from one of the selected cards, it should preserve the source `card_id` on the corresponding token(s).
- `[MAP-2]` If a rendered token inflects a card word (example: token `geht`, card word `gehen`), the token is treated as a card word and points to the `gehen` card.
- `[MAP-3]` If a grouped expression realizes a card lemma across multiple visible tokens (example: `gebt ... auf` for `aufgeben`), the group is treated as a card-word match and all participating tokens preserve the same source `card_id` when the model can determine it.
- `[MAP-4]` Group-aware matching applies to separable verbs and multi-word expressions whenever the structured output provides a matching `groups[].phrase`, shared `card_id` across participating tokens, or both.
- `[MAP-5]` If multiple cards still match the same rendered token or group after deterministic recovery, the backend picks the first candidate in visible card order.
- `[MAP-6]` "Go to card" opens the backend-resolved card. For grouped phrases with multiple possible matches, that is the first visible-order match.
- `[MAP-7]` Matching logic must be encapsulated behind language-aware helpers so future non-space-delimited support can replace the implementation without rewriting the UI.
- `[MAP-8]` Matching must not rely only on the model's annotations. The backend performs a deterministic check against card data so card linking remains stable and testable.
- `[MAP-9]` The deterministic check uses visible card order, normalized card data, the structured `lemma`, `groups[].phrase`, and preserved `card_id` fields to confirm or recover the card mapping for inflected and grouped realizations.
- `[MAP-10]` The frontend only renders backend-resolved card-link metadata. It does not decide which card a token or group belongs to.

### Text reconstruction & validation

The frontend reconstructs visible text from the `tokens` array using `space_after`:

```
for each token:
  append token.word
  if token.space_after != false AND not last token:
    append " "
```

**The reconstructed text must match the `original` field** (after whitespace normalization). This is the contract between the LLM output and the renderer.

#### Per-sentence fallback

If reconstruction doesn't match `original` for a given sentence:
1. `FB-S1.` Render that sentence using `original` as plain (unstyled) text — no clickable words.
2. `FB-S2.` The sentence translation icon still works (uses the `translation` field).
3. `FB-S3.` Other sentences in the story that passed validation render normally with full annotations.
4. `FB-S4.` A subtle indicator (e.g., dimmed text or a small icon) marks the degraded sentence so the user understands why it's not interactive.

This is a **per-sentence** fallback, not per-story. One bad sentence doesn't break the rest.

#### Prompt instructions for tokenization reliability

The system-level suffix appended to the prompt must include these instructions to reduce tokenization errors:

- `[PROMPT-1]` "Each token's `word` field must contain exactly the text as it appears in the sentence."
- `[PROMPT-2]` "Do not split numbers (`3.14`), abbreviations (`z.B.`), or hyphenated words (`schwarz-weiß`) into multiple tokens."
- `[PROMPT-3]` "Punctuation (periods, commas, colons, semicolons, quotes, brackets, dashes, Spanish opening punctuation, and similar marks) must be separate tokens unless the mark is part of an unsplittable token covered by the previous rule, such as `3.14`, `z.B.`, or `schwarz-weiß`."
- `[PROMPT-4]` "Set `space_after` to `false` on any token that is directly followed by punctuation or a closing quote/bracket with no space."
- `[PROMPT-5]` "The concatenation of all token `word` fields (with spaces where `space_after` is true) must exactly match the `original` field."
- `[PROMPT-6]` "For Spanish, treat opening `¿` and `¡` as punctuation tokens attached to the interrogative/exclamative span with no interior spacing."
- `[PROMPT-7]` "The input cards include Anki `card_id` values. Whenever you output a word or grouped realization derived from one of those cards, preserve the source `card_id` on the corresponding token(s)."

#### Example: Dialogue with quotes

```json
{
  "original": "\"Hallo\", sagte er.",
  "translation": "\"Hello,\" he said.",
  "tokens": [
    {"word": "\"", "pos": "PUNCT", "space_after": false},
    {"word": "Hallo", "translation": "hello", "pos": "INTJ", "lemma": "hallo", "ipa": "/haˈloː/", "space_after": false},
    {"word": "\"", "pos": "PUNCT", "space_after": false},
    {"word": ",", "pos": "PUNCT"},
    {"word": "sagte", "translation": "said", "pos": "VERB", "lemma": "sagen", "ipa": "/ˈzaːɡtə/"},
    {"word": "er", "translation": "he", "pos": "PRON", "lemma": "er", "ipa": "/eːɐ̯/", "space_after": false},
    {"word": ".", "pos": "PUNCT"}
  ],
  "groups": []
}
```

Reconstruction: `"` + `Hallo` + `"` + `,` + ` ` + `sagte` + ` ` + `er` + `.` → `"Hallo", sagte er.`

---

## 5. UX Requirements

### 5.1 Story rendering (annotated mode)

- `[UX-5.1-1]` The story is rendered as structured Svelte components, not `{@html}`.
- `[UX-5.1-2]` Each word is a clickable `<span>`. Paragraphs and sentences are structurally rendered.
- `[UX-5.1-3]` Vocabulary card words are visually distinct: different text color from regular words.
- `[UX-5.1-4]` Regular words use the default text style and show an underline on hover.
- `[UX-5.1-5]` Punctuation tokens are rendered inline, not clickable, and have no hover effect.
- `[UX-5.1-6]` Paragraph structure comes only from the structured payload; annotated mode does not render model-supplied raw HTML.

### 5.2 Word tooltip

Two trigger modes, configurable in Settings (`tooltip_trigger`):
- `[UX-5.2-1]` **Click mode** (`"click"`): Click a word to open the tooltip. Click outside or press X to close.
- `[UX-5.2-2]` **Modifier+hover mode** (`"modifier_hover"`): Hold `Shift` and hover over a word to open the tooltip. Tooltip stays open while the modifier is held and the cursor is over a word. Moving away or releasing the key closes it. X button also closes.

The tooltip is a custom Svelte component (not a native `title` attribute). It is:
- `[UX-5.2-3]` Instant (no delay).
- `[UX-5.2-4]` Styled to match the theme (light/dark mode).
- `[UX-5.2-5]` Positioned near the target word (above or below depending on viewport space).
- `[UX-5.2-6]` Has an X close button.

**Tab 1 — Translation** (shown for all words):

| Section | Content |
|---------|---------|
| Word | The word as it appears + IPA pronunciation |
| Translation | Contextual meaning in `translation_language` |
| Part of speech | Human-readable label (e.g., "Verb" not "VERB") |
| Lemma | Dictionary form (e.g., "laufen" for "lief") |
| Group info | If the word belongs to a group: "Part of **aufstehen** — to get up" (and highlight the other group members in the story) |

- `[UX-5.2-7]` If `translation`, `lemma`, or `ipa` is missing for a non-punctuation token, that field is simply hidden in the tooltip instead of showing placeholder text.

**Tab 2 — Card** (shown only for vocabulary card words):

| Section | Content |
|---------|---------|
| Anki definition | The `definition` field from the card |
| Example sentence | The `sentence` field from the card |
| Action | "Go to card" button → opens Anki browser filtered to this card |

### 5.3 Word hover behavior

- `[UX-5.3-1]` Hovering over a word underlines it (visual affordance that it's clickable).
- `[UX-5.3-2]` If the word belongs to a group, hovering highlights all group members with a shared background or underline style.

### 5.4 Sentence translation

- `[UX-5.4-1]` A small clickable icon appears at the end of each sentence (e.g., a translate icon or speech bubble).
- `[UX-5.4-2]` Clicking the icon shows the sentence translation in a tooltip/popover near the icon.
- `[UX-5.4-3]` Clicking away or pressing the X button closes it.

### 5.5 Toggle & settings

- `[UX-5.5-1]` Annotated mode is a toggle in the Settings UI (not in the story window).
- `[UX-5.5-2]` The toggle lives in a **new dedicated settings tab**.
- `[UX-5.5-3]` When the selected provider doesn't support structured output, the checkbox is **disabled** and turns off automatically in the current settings session with an inline notification: "Annotated mode requires a structured-output-capable provider."
- `[UX-5.5-4]` Provider-switch side effects are persisted only when the user clicks `OK`, matching existing Settings dialog behavior.
- `[UX-5.5-5]` When the user switches back to a supported provider, the checkbox becomes enabled again (but remains off — user must re-enable).
- `[UX-5.5-6]` The setting takes effect on the next story generation (no restart needed).
- `[UX-5.5-7]` `target_language`, `translation_language`, and `tooltip_trigger` are new fields in this dedicated tab.
- `[UX-5.5-8]` Missing `target_language` or `translation_language` blocks annotated generation with a user-visible error.
- `[UX-5.5-9]` When the story window opens Settings, and the user clicks `OK`, the story window rerenders using the new settings, preserving current behavior.
- `[UX-5.5-10]` There is no separate `clickable_words_in_story` toggle anymore. The user chooses plain mode or annotated mode.

### 5.6 Plain text mode (annotated off or unsupported provider)

- `[UX-5.6-1]` Behavior is identical to today: raw story text, regex card highlighting, `{@html}` rendering.
- `[UX-5.6-2]` No banner or warning — the user made this choice explicitly via Settings.

---

## 6. Tweak Button Behavior

### Current behavior (plain text mode)
1. Story generated → `conversation = [{user: prompt}, {assistant: story_text}]`
2. User clicks tweak → `conversation + [{user: tweak_prompt}]` sent to LLM
3. LLM returns refined story as plain text
4. Conversation grows with each tweak

### Annotated mode behavior
1. Story generated → LLM returns structured JSON
2. Python reconstructs **plain story text** from the token stream for conversation history
3. `conversation = [{user: prompt}, {assistant: plain_story_text}]` — no JSON in conversation
4. User clicks tweak → `conversation + [{user: tweak_prompt}]` sent to LLM, **with structured output requested again**
5. LLM returns a new structured JSON response (full annotations on the tweaked story)
6. Plain text extracted again for conversation history

### Why plain text in conversation
- `[TWK-1]` JSON is 3-4x larger than the story text. Accumulating JSON across tweaks would hit `max_prompt_tokens` quickly.
- `[TWK-2]` The LLM doesn't need to see the annotations to refine the story — it only needs the story text.
- `[TWK-3]` Each response independently requests structured output, so annotations are always fresh and consistent with the tweaked text.

---

## 7. TTS Integration

- `[TTS-1]` TTS receives the **plain story text** reconstructed from tokens.
- `[TTS-2]` Paragraph breaks are preserved as pauses/newlines in the TTS input.
- `[TTS-3]` No change to TTS flow: the extraction happens in Python before passing to the TTS pipeline.
- `[TTS-4]` The existing TTS auto-generate behavior applies: if enabled, TTS runs after generation (or tweak) completes.

---

## 8. Hobo Mode

- `[HOBO-1]` Hobo mode is **not affected** by this feature. It renders the prompt for copy-paste as before.
- `[HOBO-2]` Annotated mode setting is ignored when hobo mode is active.

---

## 9. Error Handling & Fallback

| ID | Scenario | Behavior |
|----|----------|----------|
| `ERR-1` | LLM returns invalid JSON | Retry the same request once. If it fails again, show an annotated-mode error telling the user to turn annotated mode off and contact the developer. |
| `ERR-2` | LLM returns valid JSON but wrong schema | Retry the same request once. If it fails again, show the same annotated-mode error. |
| `ERR-3` | Token reconstruction doesn't match `original` for a sentence | **Per-sentence fallback**: that sentence renders as plain text from `original`. Other sentences render with full annotations. Subtle visual indicator on the degraded sentence. |
| `ERR-4` | Orphan group references (token `group` ID has no matching entry in `groups`) | Ignore the group — render the token normally without group highlighting. |
| `ERR-5` | Provider doesn't support structured output | Annotated mode is disabled in Settings. Cannot reach this state at runtime. |
| `ERR-6` | Annotated mode OFF | Current behavior — no change. |
| `ERR-7` | Story truncated (`finish_reason: "length"`) | Show whatever complete sentences were parsed. If the response is not valid enough to parse after one retry, show the annotated-mode error. |

---

## 10. Architecture Notes (High Level)

### Provider abstraction
- `[ARCH-1]` `llm.py` provider functions (`_call_openai`, `_call_gemini`, etc.) need an optional parameter to request structured output. The mechanism differs per provider (OpenAI uses `response_format`, Gemini uses `generationConfig` fields).
- `[ARCH-2]` A shared JSON schema definition lives in Python (dict/constant) and is passed to provider functions that support it. The same schema description is embedded in the prompt for additional reliability.
- `[ARCH-3]` `Local` support is implemented first for TDD/e2e purposes, but the abstraction must stay clean for OpenAI and Gemini production support.
- `[ARCH-4]` It is important to keep the strategies distinct during the implementation. New providers will be added, so proper encapsulation and cleanliness is important.

### Prompt construction
- `[ARCH-5]` The user's Jinja2 template produces the story instructions (same as today).
- `[ARCH-5a]` During prompt rendering, `target_language` and `translation_language` are available as explicit top-level template variables. The legacy prompt-level `Language` variable is not injected.
- `[ARCH-6]` When annotated mode is ON, a **system-level suffix** is appended after the rendered template, instructing the LLM to return structured JSON. This suffix includes the schema description, `target_language`, and `translation_language`.
- `[ARCH-6a]` `target_language` replaces the removed prompt-level `Language` variable as the authoritative language input for annotated mode.
- `[ARCH-7]` Prompt validation in annotated mode includes a second, LLM-based suitability check in addition to Jinja validation.
- `[ARCH-8]` The user never sees or edits this suffix — it is managed by the system.

### Frontend
- `[ARCH-9]` `StoryResult.svelte` detects whether the response is structured (`story_data` present) or plain text (`story` string), and renders accordingly.
- `[ARCH-10]` The word tooltip is a new Svelte component.
- `[ARCH-11]` `word-highlighter.ts` continues to exist for plain text mode. Not used in annotated mode.
- `[ARCH-12]` Annotated mode must render from structured paragraphs/sentences/tokens only.
- `[ARCH-13]` Python resolves token/group-to-card links before data reaches Svelte. The frontend only renders the resolved state.

### Data flow summary
```
[Annotated ON]
User template → Jinja2 render → append JSON schema suffix →
LLM (with response_format where supported) → JSON response →
Python: parse JSON, resolve card links, reconstruct plain text from tokens →
Frontend: {story_data, story_text, conversation(plain), annotated: true}

[Annotated OFF or unsupported provider]
User template → Jinja2 render → LLM → plain text →
Frontend: {story, conversation, annotated: false}
(current behavior, unchanged)
```

---

## 11. TDD Test Spec

### E2E acceptance tests

- `[E2E-1]` Annotated settings tab is reachable in the real Settings dialog and shows the annotated-mode controls.
- `[E2E-2]` With provider=`local`, annotated mode can be enabled, saved, and reloaded.
- `[E2E-3]` With an unsupported provider selected, annotated mode is disabled in the current settings session and the inline notification is visible.
- `[E2E-4]` If `target_language` is missing in annotated mode, generation fails with a user-visible error.
- `[E2E-5]` If `translation_language` is missing in annotated mode, generation fails with a user-visible error.
- `[E2E-6]` Annotated generation with the local test server succeeds end-to-end and returns `story_data` rather than plain `storyHtml`.
- `[E2E-7]` Annotated rendering uses structured paragraphs/sentences/tokens and does not depend on raw HTML returned by the model.
- `[E2E-8]` Clicking a regular annotated token opens the tooltip and shows translation/POS/lemma/IPA.
- `[E2E-9]` If a non-punctuation token is missing `translation`, `lemma`, or `ipa`, the corresponding field is hidden rather than showing placeholder text.
- `[E2E-10]` Clicking a sentence translation control opens the sentence translation popover.
- `[E2E-11]` Annotated generation preserves `card_id` on card-derived tokens, and lemma/inflection-aware backend matching works end-to-end: a rendered form like `geht` links to the `gehen` card.
- `[E2E-12]` Group-aware card matching works end-to-end: a separable realization like `gebt ... auf` links to the `aufgeben` card, highlights all participating tokens, and preserves the same source `card_id` across the participating card-derived tokens when the model provides it.
- `[E2E-13]` If multiple cards match the same token/group after backend recovery, the chosen card is deterministic by visible card order and "Go to card" opens that first visible-order match.
- `[E2E-14]` Annotated tweak flow stores plain reconstructed text in conversation history and requests structured output again on the next turn.
- `[E2E-15]` Annotated TTS uses reconstructed plain text with paragraph breaks preserved.
- `[E2E-16]` If one sentence fails reconstruction validation, only that sentence degrades while the rest of the story remains interactive.
- `[E2E-17]` If annotated JSON is invalid, the app retries once; if the retry also fails, the annotated-mode error is shown.
- `[E2E-18]` Opening Settings from the story window and clicking `OK` rerenders the existing story window with the new settings, matching current behavior.
- `[E2E-19]` Hobo mode ignores annotated mode and continues to use the existing hobo flow.
- `[E2E-20]` The deterministic backend check can recover/confirm a card link for an inflected token or grouped expression even when the visible surface form differs from the card word.
- `[E2E-21]` The prompt validator may show an incompatibility message to the user, but the user can still save the prompt in Settings.
- `[E2E-22]` Annotated prompt rendering uses `target_language`; the removed prompt-level `Language` variable is not required.

### Later non-e2e tests

- `[TDD-L1]` Unit, integration, and Svelte test coverage should be added after the e2e acceptance suite is specified and agreed.
