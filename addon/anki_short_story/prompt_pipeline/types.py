"""Types for the shared prompt assembly pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

PromptMode = Literal["normal", "annotated"]


@dataclass(frozen=True)
class PromptAssemblyResult:
    """Shared output from prompt assembly."""

    instructions: str
    cards_xml: str
    prompt: str
    variable_block: str = ""
    variable_choices: dict[str, str] = field(default_factory=dict)
    changes: list[str] = field(default_factory=list)
