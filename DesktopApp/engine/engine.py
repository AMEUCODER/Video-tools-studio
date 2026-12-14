"""The single entry point used by the CLI toolbox, FastAPI backend, and React PWA."""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from engine.base_tool import ToolContext
from engine.errors import EngineError
from engine.media_io import get_out_root, get_skill_path
from engine.outputs import ToolOutput
from engine.schemas.responses import ToolInfo
from engine.schemas.validation import validate_params
from engine.tool_registry import ToolRegistry


class Engine:
    def __init__(self) -> None:
        self.registry = ToolRegistry()
        self.registry.discover()

    def list_tools(self) -> list[str]:
        return self.registry.names()

    def describe_tools(self) -> list[ToolInfo]:
        return self.registry.infos()

    def run(
        self,
        tool: str,
        input_path: Path | str | None = None,
        params: dict[str, Any] | None = None,
    ) -> ToolOutput:
        tool_obj = self.registry.get(tool)
        resolved_input = Path(input_path).resolve() if input_path else None
        if tool_obj.accepts != "none" and resolved_input is None:
            # Allow tools like voiceover_script or cut_render to work if they allow optional input via params
            if tool_obj.accepts == "video" and tool not in {"cut_render", "voiceover_script"}:
                raise EngineError(f"Tool '{tool}' requires an input {tool_obj.accepts} file.")

        if resolved_input is not None and not resolved_input.exists():
            raise EngineError(f"Input file not found: {resolved_input}")

        clean = validate_params(tool_obj.params, params)
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ToolContext(
                work_dir=Path(tmp),
                out_root=get_out_root(),
                skill_path=get_skill_path(),
            )
            result = tool_obj.run(resolved_input, clean, ctx)
            if not isinstance(result, ToolOutput):
                raise EngineError(f"Tool '{tool}' did not return a ToolOutput.")
            return result


_default: Engine | None = None


def get_engine() -> Engine:
    global _default
    if _default is None:
        _default = Engine()
    return _default


def run(
    tool: str,
    input_path: Path | str | None = None,
    params: dict[str, Any] | None = None,
) -> ToolOutput:
    return get_engine().run(tool, input_path, params)
