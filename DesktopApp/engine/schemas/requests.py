"""Data contracts describing what a tool accepts. Shared by the UI, CLI, and API."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParamSpec:
    """One option of a tool. The React PWA and CLI both build controls from this.

    kind:
      "slider"    float between min and max (optional step)
      "int"       integer between min and max
      "choice"    one of `choices`
      "bool"      on/off switch
      "text"      single-line text
      "textarea"  multi-line text (scripts, URLs, rules)
    """

    name: str
    label: str
    kind: str
    default: Any
    min: float | None = None
    max: float | None = None
    step: float | None = None
    choices: list[str] = field(default_factory=list)
    help: str = ""


@dataclass
class RunRequest:
    """What a client sends to run one tool (an optional media file travels separately)."""

    tool: str
    params: dict[str, Any] = field(default_factory=dict)
