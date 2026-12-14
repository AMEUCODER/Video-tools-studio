"""CLI toolbox matching image_tools_studio/DesktopApp/toolbox.py: list, try, new."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from engine.engine import get_engine

TOOLS_DIR = Path(__file__).resolve().parent / "engine" / "tools"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="toolbox.py", description="Video Tools Studio CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List auto-discovered video tools")

    p_try = sub.add_parser("try", help="Run a tool from the CLI")
    p_try.add_argument("tool", help="Tool name (e.g. upscale, cut_render, feed_skill)")
    p_try.add_argument("input", nargs="?", default=None, help="Optional input video/audio path")
    p_try.add_argument("--params", default="{}", help="JSON params dict")
    p_try.add_argument("--out", default=None, help="Optional output file path")

    p_new = sub.add_parser("new", help="Scaffold a new tool folder in engine/tools/")
    p_new.add_argument("name", help="Human name, e.g. 'Trim Silence'")

    args = parser.parse_args(argv)
    engine = get_engine()

    if args.cmd == "list":
        for info in engine.describe_tools():
            print(f"{info.name:<18} [{info.accepts} -> {info.produces}]  {info.description}")
        return 0

    if args.cmd == "try":
        params = json.loads(args.params)
        res = engine.run(args.tool, args.input, params)
        if args.out:
            out_p = Path(args.out)
            out_p.write_bytes(res.data)
            print(f"Wrote {len(res.data):,} bytes -> {out_p}")
        elif res.kind in {"json", "markdown", "subtitles"}:
            print(res.data.decode("utf-8"))
        else:
            out_p = Path(f"out_{args.tool}.{res.extension}")
            out_p.write_bytes(res.data)
            print(f"Wrote {len(res.data):,} bytes -> {out_p}")
        return 0

    if args.cmd == "new":
        slug = re.sub(r"[^a-z0-9]+", "_", args.name.lower()).strip("_")
        cls_name = "".join(p.capitalize() for p in slug.split("_")) + "Tool"
        folder = TOOLS_DIR / slug
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "__init__.py").write_text(f"from engine.tools.{slug}.tool import {cls_name}\n", encoding="utf-8")
        (folder / "tool.py").write_text(
            f'from __future__ import annotations\nfrom pathlib import Path\nfrom typing import Any\n'
            f'from engine.base_tool import BaseTool, ToolContext\n'
            f'from engine.outputs import ToolOutput\n\n\n'
            f'class {cls_name}(BaseTool):\n'
            f'    name = "{slug}"\n'
            f'    label = "{args.name}"\n'
            f'    description = "TODO"\n'
            f'    accepts = "video"\n'
            f'    produces = "video"\n'
            f'    params = []\n\n'
            f'    def run(self, input_path: Path | None, params: dict[str, Any], ctx: ToolContext) -> ToolOutput:\n'
            f'        raise NotImplementedError\n',
            encoding="utf-8",
        )
        print(f"Created tool scaffold at {folder}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
