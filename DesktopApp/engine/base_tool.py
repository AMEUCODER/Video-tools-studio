"""The contract every video tool follows. One tool = one folder in engine/tools/."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar

from engine.outputs import ToolOutput
from engine.schemas.requests import ParamSpec
from engine.schemas.responses import ToolInfo


@dataclass
class ToolContext:
    """Shared context handed to every tool call."""

    work_dir: Path
    out_root: Path
    skill_path: Path


class BaseTool(ABC):
    name: ClassVar[str] = ""          # registry key, also used in /api/tools/<name>
    label: ClassVar[str] = ""         # text shown in the UI
    description: ClassVar[str] = ""
    params: ClassVar[list[ParamSpec]] = []
    accepts: ClassVar[str] = "video"    # "video", "audio", or "none"
    produces: ClassVar[str] = "video"   # "video", "audio", "subtitles", "json", "markdown"

    @abstractmethod
    def run(
        self,
        input_path: Path | None,
        params: dict[str, Any],
        ctx: ToolContext,
    ) -> ToolOutput:
        """Execute the tool with validated params and optional input media path."""

    def info(self) -> ToolInfo:
        return ToolInfo(
            name=self.name,
            label=self.label or self.name,
            description=self.description,
            params=list(self.params),
            accepts=self.accepts,
            produces=self.produces,
        )
