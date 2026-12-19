"""Wan 2.2 TI2V-5B local video generation tool (Text-to-Video & Image-to-Video)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.base_tool import BaseTool, ToolContext
from engine.errors import EngineError, ModelUnavailable, ParamError
from engine.media_io import probe_media
from engine.outputs import ToolOutput
from engine.schemas.requests import ParamSpec

_RESOLUTIONS = {
    "480x832 (9:16)": (480, 832),
    "832x480 (16:9)": (832, 480),
    "704x1280 (9:16 HD)": (704, 1280),
    "1280x704 (16:9 HD)": (1280, 704),
}

_PIPE_CACHE: dict[tuple[str, str, bool, bool], Any] = {}


def _load_wan_pipeline(
    model_id: str,
    device: str,
    low_vram_offload: bool,
    has_image: bool,
) -> tuple[Any, Any, Any, Any]:
    try:
        import torch
        import diffusers
        from diffusers.utils import export_to_video, load_image
    except ImportError as exc:
        raise ModelUnavailable(
            "Wan 2.2 requires torch, diffusers, transformers, accelerate, and sentencepiece. "
            "Install with: pip install torch diffusers transformers accelerate sentencepiece imageio[ffmpeg]"
        ) from exc

    resolved_device = device
    if resolved_device == "auto":
        resolved_device = "cuda" if torch.cuda.is_available() else "cpu"

    cache_key = (model_id, resolved_device, low_vram_offload, has_image)
    if cache_key in _PIPE_CACHE:
        return _PIPE_CACHE[cache_key], torch, load_image, export_to_video

    dtype = torch.bfloat16 if resolved_device == "cuda" else torch.float32
    pipe_cls = (
        getattr(diffusers, "WanImageToVideoPipeline", None) if has_image else None
    ) or getattr(diffusers, "WanPipeline", None)
    if pipe_cls is None:
        raise ModelUnavailable(
            "Installed diffusers version does not include WanPipeline. Upgrade with: pip install -U diffusers"
        )

    pipe = pipe_cls.from_pretrained(model_id, torch_dtype=dtype)
    if low_vram_offload and resolved_device == "cuda" and hasattr(pipe, "enable_model_cpu_offload"):
        pipe.enable_model_cpu_offload()
    else:
        pipe.to(resolved_device)

    if low_vram_offload and hasattr(pipe, "enable_vae_tiling"):
        pipe.enable_vae_tiling()

    _PIPE_CACHE[cache_key] = pipe
    return pipe, torch, load_image, export_to_video


class WanGenerateTool(BaseTool):
    name = "wan_generate"
    label = "Wan 2.2 TI2V (5B)"
    description = "Local Text-to-Video & Image-to-Video using Wan-AI/Wan2.2-TI2V-5B-Diffusers."
    accepts = "none"
    produces = "video"
    params = [
        ParamSpec(
            "prompt",
            "Prompt",
            "textarea",
            "",
        ),
        ParamSpec(
            "negative_prompt",
            "Negative Prompt",
            "text",
            "static, blurry, overexposed, subtitles, watermark, low quality",
        ),
        ParamSpec(
            "resolution",
            "Resolution",
            "choice",
            "480x832 (9:16)",
            choices=list(_RESOLUTIONS.keys()),
        ),
        ParamSpec("num_frames", "Frames", "int", 49, min=17, max=121),
        ParamSpec("steps", "Inference Steps", "int", 30, min=10, max=50),
        ParamSpec("guidance_scale", "Guidance Scale", "slider", 5.0, min=1.0, max=10.0, step=0.5),
        ParamSpec("fps", "FPS", "int", 24, min=8, max=30),
        ParamSpec("seed", "Seed (-1 = random)", "int", -1, min=-1, max=2147483647),
        ParamSpec("device", "Device", "choice", "auto", choices=["auto", "cuda", "cpu"]),
        ParamSpec("low_vram_offload", "CPU Offload (Low VRAM)", "bool", True),
        ParamSpec("model_id", "Hugging Face Model ID", "text", "Wan-AI/Wan2.2-TI2V-5B-Diffusers"),
    ]

    def run(
        self,
        input_path: Path | None,
        params: dict[str, Any],
        ctx: ToolContext,
    ) -> ToolOutput:
        prompt = params["prompt"].strip()
        if not prompt:
            raise ParamError("Please enter a prompt for Wan 2.2 video generation.")

        has_image = input_path is not None and input_path.suffix.lower() in {
            ".png", ".jpg", ".jpeg", ".webp", ".bmp",
        }
        pipe, torch, load_image, export_to_video = _load_wan_pipeline(
            model_id=params["model_id"].strip() or "Wan-AI/Wan2.2-TI2V-5B-Diffusers",
            device=params["device"],
            low_vram_offload=bool(params["low_vram_offload"]),
            has_image=has_image,
        )

        width, height = _RESOLUTIONS[params["resolution"]]
        call_kwargs: dict[str, Any] = {
            "prompt": prompt,
            "negative_prompt": params["negative_prompt"],
            "width": width,
            "height": height,
            "num_frames": int(params["num_frames"]),
            "num_inference_steps": int(params["steps"]),
            "guidance_scale": float(params["guidance_scale"]),
        }
        if has_image and input_path is not None:
            call_kwargs["image"] = load_image(str(input_path)).resize((width, height))

        seed = int(params["seed"])
        if seed >= 0:
            call_kwargs["generator"] = torch.Generator(device="cpu").manual_seed(seed)

        result = pipe(**call_kwargs)
        frames = result.frames[0] if hasattr(result, "frames") else result
        out_mp4 = ctx.work_dir / "wan_output.mp4"
        export_to_video(frames, str(out_mp4), fps=int(params["fps"]))
        if not out_mp4.exists():
            raise EngineError("Wan 2.2 pipeline did not produce an output MP4.")

        meta = probe_media(out_mp4)
        meta["model_id"] = params["model_id"]
        meta["mode"] = "image-to-video" if has_image else "text-to-video"
        return ToolOutput.from_file(out_mp4, kind="video", mime="video/mp4", metadata=meta)
