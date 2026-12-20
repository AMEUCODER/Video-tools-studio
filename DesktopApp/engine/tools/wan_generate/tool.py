"""Wan 2.2 TI2V-5B video generation tool (Cloud HF Inference for 2GB VRAM laptops + optional local Diffusers)."""
from __future__ import annotations

import os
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


def _run_hf_inference(
    model_id: str,
    prompt: str,
    hf_token: str,
    input_path: Path | None,
    has_image: bool,
    out_mp4: Path,
) -> None:
    try:
        from huggingface_hub import InferenceClient
    except ImportError as exc:
        raise ModelUnavailable(
            "huggingface_hub is not installed. Run: pip install --upgrade huggingface_hub"
        ) from exc

    token = (hf_token or os.getenv("HF_TOKEN", "")).strip()
    if not token:
        raise ModelUnavailable(
            "HF_TOKEN is required for Hugging Face Inference Providers. "
            "Set HF_TOKEN in .env or paste it into the 'HF Token' field "
            "(create a token with 'Make calls to Inference Providers' permission at huggingface.co/settings/tokens)."
        )

    client = InferenceClient(provider="auto", api_key=token)
    if has_image and input_path is not None:
        video_bytes = client.image_to_video(
            image=input_path.read_bytes(),
            prompt=prompt,
            model=model_id,
        )
    else:
        video_bytes = client.text_to_video(
            prompt=prompt,
            model=model_id,
        )

    if not video_bytes:
        raise EngineError("Hugging Face Inference returned empty video bytes.")
    out_mp4.write_bytes(video_bytes)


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
            "Local Diffusers mode requires torch, diffusers, transformers, accelerate, and sentencepiece. "
            "For a 2 GB VRAM laptop, switch 'Execution Mode' to 'hf_inference (Cloud / 0 GB VRAM)'."
        ) from exc

    resolved_device = "cuda" if (device == "auto" and torch.cuda.is_available()) else ("cpu" if device == "auto" else device)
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
    description = "Text-to-Video & Image-to-Video with Wan-AI/Wan2.2-TI2V-5B (Cloud HF Inference for 2GB VRAM, or Local GPU)."
    accepts = "none"
    produces = "video"
    params = [
        ParamSpec("prompt", "Prompt", "textarea", ""),
        ParamSpec(
            "execution_mode",
            "Execution Mode",
            "choice",
            "hf_inference (Cloud / 0 GB VRAM)",
            choices=["hf_inference (Cloud / 0 GB VRAM)", "local_diffusers (24 GB+ VRAM GPU)"],
        ),
        ParamSpec("hf_token", "HF Token (optional if HF_TOKEN in .env)", "text", ""),
        ParamSpec(
            "negative_prompt",
            "Negative Prompt (local mode)",
            "text",
            "static, blurry, overexposed, subtitles, watermark, low quality",
        ),
        ParamSpec(
            "resolution",
            "Resolution (local mode)",
            "choice",
            "480x832 (9:16)",
            choices=list(_RESOLUTIONS.keys()),
        ),
        ParamSpec("num_frames", "Frames (local mode)", "int", 49, min=17, max=121),
        ParamSpec("steps", "Inference Steps (local mode)", "int", 30, min=10, max=50),
        ParamSpec("guidance_scale", "Guidance Scale (local mode)", "slider", 5.0, min=1.0, max=10.0, step=0.5),
        ParamSpec("fps", "FPS (local mode)", "int", 24, min=8, max=30),
        ParamSpec("seed", "Seed (-1 = random)", "int", -1, min=-1, max=2147483647),
        ParamSpec("low_vram_offload", "CPU Offload (local mode)", "bool", True),
        ParamSpec("model_id", "Hugging Face Model ID", "text", "Wan-AI/Wan2.2-TI2V-5B"),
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
        model_id = params["model_id"].strip() or "Wan-AI/Wan2.2-TI2V-5B"
        out_mp4 = ctx.work_dir / "wan_output.mp4"

        if params["execution_mode"].startswith("hf_inference"):
            _run_hf_inference(
                model_id=model_id,
                prompt=prompt,
                hf_token=params["hf_token"],
                input_path=input_path,
                has_image=has_image,
                out_mp4=out_mp4,
            )
        else:
            local_model = "Wan-AI/Wan2.2-TI2V-5B-Diffusers" if model_id == "Wan-AI/Wan2.2-TI2V-5B" else model_id
            pipe, torch, load_image, export_to_video = _load_wan_pipeline(
                model_id=local_model,
                device="auto",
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
            export_to_video(frames, str(out_mp4), fps=int(params["fps"]))

        if not out_mp4.exists():
            raise EngineError("Wan 2.2 did not produce an output MP4.")

        meta = probe_media(out_mp4)
        meta["model_id"] = model_id
        meta["execution_mode"] = params["execution_mode"]
        meta["mode"] = "image-to-video" if has_image else "text-to-video"
        return ToolOutput.from_file(out_mp4, kind="video", mime="video/mp4", metadata=meta)
