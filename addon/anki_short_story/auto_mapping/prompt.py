"""LLM prompt construction for auto-mapping."""

from __future__ import annotations

SYSTEM_PROMPT = """\
You are a field mapping assistant for a language learning flashcard system (Anki).
Given a note type's field names and sample content, determine which fields map to:
- "target_word": the word or phrase being learned (in the target language)
- "definition": the meaning, translation, or explanation of the word
- "target_sentence": an example sentence using the word

Respond with ONLY a JSON object in one of these two formats:

If this IS a language learning note type:
{"target_word": "ExactFieldName", "definition": "ExactFieldName", "target_sentence": "ExactFieldName"}

If this is NOT a language learning note type (e.g. geography, math, history, programming):
{"not_language": true}

Rules:
- Field names in your response MUST exactly match one of the provided field names (case-sensitive)
- Each of the three roles must map to a DIFFERENT field
- Do not add any text, explanation, or markdown outside the JSON object
- If you are unsure, make your best guess based on field names and content"""


def build_prompt(
    model_name: str,
    field_names: list[str],
    sample_cards: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Build the messages list for the LLM call.

    Uses a single user message (combining instructions + data) for
    cross-provider compatibility (Gemini doesn't support system role well).
    """
    lines = [
        SYSTEM_PROMPT,
        "",
        "---",
        "",
        f'Note type: "{model_name}"',
        f"Fields: {', '.join(field_names)}",
    ]

    if sample_cards:
        for i, card in enumerate(sample_cards, 1):
            lines.append(f"\nSample card {i}:")
            for name in field_names:
                value = card.get(name, "")
                lines.append(f'- {name}: "{value}"')
    else:
        lines.append(
            "\nNo sample cards available. Use field names only to determine mappings."
        )

    return [{"role": "user", "content": "\n".join(lines)}]
