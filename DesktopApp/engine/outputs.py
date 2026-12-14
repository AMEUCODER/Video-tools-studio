"""Structured output container returned by every video tool."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ToolOutput:
    """Unified result returned by BaseTool.run() and serialized by Backend / CLI."""

    kind: str                           # "video", "audio", "subtitles", "json", "markdown"
    mime: str                           # e.g. "video/mp4", "audio/mpeg", "application/json", "text/markdown"
    extension: str                      # e.g. "mp4", "mp3", "ass", "json", "md"
    data: bytes
    metadata: dict[str, Any] = field(default_factory=dict)
    file_path: Path | None = None       # optional saved path on disk (e.g. out/...)
    extra_files: dict[str, bytes] = field(default_factory=dict)

    @classmethod
    def from_file(
        cls,
        path: Path,
        kind: str,
        mime: str,
        metadata: dict[str, Any] | None = None,
        extra_files: dict[str, bytes] | None = None,
    ) -> "ToolOutput":
        return cls(
            kind=kind,
            mime=mime,
            extension=path.suffix.lstrip(".") or "bin",
            data=path.read_bytes(),
            metadata=metadata or {},
            file_path=path,
            extra_files=extra_files or {},
        )
