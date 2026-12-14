"""Upscale Video tool — FFmpeg Lanczos/Bicubic/Spline scaling + optional denoise & unsharp."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from engine.base_tool import BaseTool, ToolContext
from engine.errors import EngineError
from engine.media_io import probe_media
from engine.outputs import ToolOutput
from engine.schemas.requests import ParamSpec

_FLAGS = {
    "lanczos": "lanczos",
    "bicubic": "bicubic",
    "spline": "spline",
}


class UpscaleTool(BaseTool):
    name = "upscale"
    label = "Upscale Video"
    description = "Upscale resolution (2x, 1080x1920, 1920x1080, 4K) with optional denoise & sharpening."
    accepts = "video"
    produces = "video"
    params = [
        ParamSpec(
            name="scale",
            label="Target Resolution",
            kind="choice",
            default="2x",
            choices=["2x", "1080x1920", "1920x1080", "3840x2160"],
        ),
        ParamSpec(
            name="method",
            label="Interpolation",
            kind="choice",
            default="lanczos",
            choices=["lanczos", "bicubic", "spline"],
        ),
        ParamSpec(
            name="sharpen",
            label="Sharpen Amount",
            kind="slider",
            default=0.4,
            min=0.0,
            max=2.0,
            step=0.1,
        ),
        ParamSpec(
            name="denoise",
            label="Denoise (hqdn3d)",
            kind="bool",
            default=False,
        ),
        ParamSpec(
            name="crf",
            label="Quality (CRF)",
            kind="int",
            default=18,
            min=14,
            max=28,
        ),
    ]

    def run(
        self,
        input_path: Path | None,
        params: dict[str, Any],
        ctx: ToolContext,
    ) -> ToolOutput:
        if input_path is None:
            raise EngineError("Upscale requires an input video.")

        scale_mode = params["scale"]
        flags = _FLAGS[params["method"]]
        if scale_mode == "2x":
            scale_expr = f"scale=trunc(iw*2/2)*2:trunc(ih*2/2)*2:flags={flags}"
        else:
            w, h = scale_mode.split("x")
            scale_expr = (
                f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags={flags},"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
            )

        filters = [scale_expr]
        if params["denoise"]:
            filters.append("hqdn3d=1.5:1.5:6:6")
        if params["sharpen"] > 0:
            amt = round(float(params["sharpen"]), 2)
            filters.append(f"unsharp=5:5:{amt}:5:5:0.0")
        filters.append("setsar=1")

        out_mp4 = ctx.work_dir / "upscaled.mp4"
        proc = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(input_path),
                "-vf",
                ",".join(filters),
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                str(params["crf"]),
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                str(out_mp4),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not out_mp4.exists():
            raise EngineError(f"FFmpeg upscale failed: {proc.stderr[-300:]}")

        meta = probe_media(out_mp4)
        return ToolOutput.from_file(out_mp4, kind="video", mime="video/mp4", metadata=meta)
