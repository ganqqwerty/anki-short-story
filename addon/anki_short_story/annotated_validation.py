"""Lenient validation and salvage for annotated story responses.

Keeps the strict provider-facing schema in ``annotated_schema.py`` intact,
but provides a more fault-tolerant normalization pass for backend use after
JSON has already been parsed. The goal is to preserve as much usable token
data as possible for the frontend tooltip experience.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .annotated_schema import VALID_POS_TAGS, validate_annotated_response

_EXPECTED_ARRAY_MSG = "expected array"


@dataclass
class ValidationIssue:
    """A single validation or salvage issue."""

    path: str
    message: str
    level: str = "warning"


@dataclass
class ValidationReport:
    """Summary of the lenient validation/salvage pass."""

    strict_schema_ok: bool = True
    salvageable: bool = False
    paragraph_count: int = 0
    sentence_count: int = 0
    token_count: int = 0
    group_count: int = 0
    dropped_paragraphs: int = 0
    dropped_sentences: int = 0
    dropped_tokens: int = 0
    dropped_groups: int = 0
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def issue_count(self) -> int:
        return len(self.issues)

    def add(self, path: str, message: str, level: str = "warning") -> None:
        self.issues.append(ValidationIssue(path=path, message=message, level=level))


def sanitize_annotated_response(data: Any) -> tuple[dict[str, Any] | None, ValidationReport]:
    """Return a salvaged annotated response plus a detailed validation report."""
    report = ValidationReport()
    try:
        validate_annotated_response(data)
    except ValueError as exc:
        report.strict_schema_ok = False
        report.add("root", f"strict schema validation failed: {exc}", level="error")

    if not isinstance(data, dict):
        report.add("root", f"expected object, got {type(data).__name__}", level="error")
        return None, report

    paragraphs = data.get("paragraphs")
    if not isinstance(paragraphs, list):
        report.add("root.paragraphs", _EXPECTED_ARRAY_MSG, level="error")
        return None, report

    normalized_paragraphs: list[dict[str, Any]] = []
    for pi, para in enumerate(paragraphs):
        normalized = _sanitize_paragraph(para, pi, report)
        if normalized is None:
            report.dropped_paragraphs += 1
            continue
        normalized_paragraphs.append(normalized)

    if not normalized_paragraphs:
        report.add("root.paragraphs", "no salvageable paragraphs remained after validation", level="error")
        return None, report

    report.salvageable = True
    report.paragraph_count = len(normalized_paragraphs)
    return {"paragraphs": normalized_paragraphs}, report


def _sanitize_paragraph(para: Any, pi: int, report: ValidationReport) -> dict[str, Any] | None:
    path = f"paragraphs[{pi}]"
    if not isinstance(para, dict):
        report.add(path, f"expected object, got {type(para).__name__}")
        return None

    sentences = para.get("sentences")
    if not isinstance(sentences, list):
        report.add(f"{path}.sentences", _EXPECTED_ARRAY_MSG)
        return None

    normalized_sentences: list[dict[str, Any]] = []
    for si, sent in enumerate(sentences):
        normalized = _sanitize_sentence(sent, pi, si, report)
        if normalized is None:
            report.dropped_sentences += 1
            continue
        normalized_sentences.append(normalized)

    if not normalized_sentences:
        report.add(path, "paragraph dropped because no salvageable sentences remained")
        return None

    return {"sentences": normalized_sentences}


def _sanitize_sentence(
    sent: Any,
    pi: int,
    si: int,
    report: ValidationReport,
) -> dict[str, Any] | None:
    path = f"paragraphs[{pi}].sentences[{si}]"
    if not isinstance(sent, dict):
        report.add(path, f"expected object, got {type(sent).__name__}")
        return None

    tokens = _sanitize_sentence_tokens(sent.get("tokens"), path, report)
    groups = _sanitize_sentence_groups(sent.get("groups"), path, report)
    original = _sanitize_sentence_original(sent.get("original"), tokens, path, report)
    if original is None:
        return None
    translation = _sanitize_sentence_translation(sent.get("translation"), path, report)

    if not tokens and not original:
        report.add(path, "sentence dropped because it has neither original text nor salvageable tokens")
        return None

    report.sentence_count += 1
    report.token_count += len(tokens)
    report.group_count += len(groups)
    return {
        "original": original,
        "translation": translation,
        "tokens": tokens,
        "groups": groups,
    }


def _sanitize_sentence_tokens(
    tokens_raw: Any,
    path: str,
    report: ValidationReport,
) -> list[dict[str, Any]]:
    if not isinstance(tokens_raw, list):
        report.add(f"{path}.tokens", _EXPECTED_ARRAY_MSG)
        return []

    tokens: list[dict[str, Any]] = []
    for ti, tok in enumerate(tokens_raw):
        normalized = _sanitize_token(tok, f"{path}.tokens[{ti}]", report)
        if normalized is None:
            report.dropped_tokens += 1
            continue
        tokens.append(normalized)
    return tokens


def _sanitize_sentence_groups(
    groups_raw: Any,
    path: str,
    report: ValidationReport,
) -> list[dict[str, Any]]:
    if not isinstance(groups_raw, list):
        report.add(f"{path}.groups", _EXPECTED_ARRAY_MSG)
        return []

    groups: list[dict[str, Any]] = []
    for gi, grp in enumerate(groups_raw):
        normalized = _sanitize_group(grp, f"{path}.groups[{gi}]", report)
        if normalized is None:
            report.dropped_groups += 1
            continue
        groups.append(normalized)
    return groups


def _sanitize_sentence_original(
    original: Any,
    tokens: list[dict[str, Any]],
    path: str,
    report: ValidationReport,
) -> str | None:
    if isinstance(original, str):
        return original
    if tokens:
        report.add(f"{path}.original", "missing/invalid original; reconstructed text will be used")
        return _reconstruct_from_tokens(tokens)
    report.add(f"{path}.original", "missing/invalid original and no salvageable tokens remain")
    return None


def _sanitize_sentence_translation(
    translation: Any,
    path: str,
    report: ValidationReport,
) -> str:
    if isinstance(translation, str):
        return translation
    report.add(f"{path}.translation", "missing/invalid translation; using empty string")
    return ""


def _sanitize_token(tok: Any, path: str, report: ValidationReport) -> dict[str, Any] | None:
    if not isinstance(tok, dict):
        report.add(path, f"expected object, got {type(tok).__name__}")
        return None

    word = _coerce_string(tok.get("word"))
    if word is None or word == "":
        report.add(f"{path}.word", "missing/invalid word")
        return None

    pos = tok.get("pos")
    if not isinstance(pos, str) or pos not in VALID_POS_TAGS:
        inferred_pos = "PUNCT" if _looks_like_punctuation(word) else "X"
        report.add(f"{path}.pos", f"invalid POS {pos!r}; using {inferred_pos!r}")
        pos = inferred_pos

    return {
        "word": word,
        "translation": _coerce_nullable_string(tok.get("translation"), f"{path}.translation", report),
        "pos": pos,
        "lemma": _coerce_nullable_string(tok.get("lemma"), f"{path}.lemma", report),
        "ipa": _coerce_nullable_string(tok.get("ipa"), f"{path}.ipa", report),
        "group": _coerce_nullable_int(tok.get("group"), f"{path}.group", report),
        "card_id": _coerce_nullable_int(tok.get("card_id"), f"{path}.card_id", report),
        "space_after": _coerce_nullable_bool(tok.get("space_after"), f"{path}.space_after", report),
    }


def _sanitize_group(grp: Any, path: str, report: ValidationReport) -> dict[str, Any] | None:
    if not isinstance(grp, dict):
        report.add(path, f"expected object, got {type(grp).__name__}")
        return None

    group_id = _coerce_int(grp.get("id"))
    phrase = _coerce_string(grp.get("phrase"))
    translation = _coerce_string(grp.get("translation"))

    if group_id is None:
        report.add(f"{path}.id", "missing/invalid integer id")
        return None
    if phrase is None or phrase == "":
        report.add(f"{path}.phrase", "missing/invalid phrase")
        return None
    if translation is None:
        report.add(f"{path}.translation", "missing/invalid translation")
        return None

    return {"id": group_id, "phrase": phrase, "translation": translation}


def _coerce_string(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return str(value)
    return None


def _coerce_nullable_string(value: Any, path: str, report: ValidationReport) -> str | None:
    if value is None:
        return None
    coerced = _coerce_string(value)
    if coerced is None:
        report.add(path, f"invalid string value {value!r}; using null")
        return None
    if coerced != value:
        report.add(path, f"coerced scalar value {value!r} to string")
    return coerced


def _coerce_int(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _coerce_nullable_int(value: Any, path: str, report: ValidationReport) -> int | None:
    if value is None:
        return None
    coerced = _coerce_int(value)
    if coerced is None:
        report.add(path, f"invalid integer value {value!r}; using null")
        return None
    return coerced


def _coerce_nullable_bool(value: Any, path: str, report: ValidationReport) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    report.add(path, f"invalid boolean value {value!r}; using null")
    return None


def _looks_like_punctuation(word: str) -> bool:
    return all(not ch.isalnum() for ch in word)


def _reconstruct_from_tokens(tokens: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for i, tok in enumerate(tokens):
        parts.append(tok["word"])
        if i < len(tokens) - 1 and tok.get("space_after", True) is not False:
            parts.append(" ")
    return "".join(parts)
