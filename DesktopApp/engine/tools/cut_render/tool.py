"""Smart Cut & Render tool — OpenCV high-motion + HSV similarity cuts & FFmpeg 9:16 assembly."""
from __future__ import annotations

import random
import subprocess
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from engine.base_tool import BaseTool, ToolContext
from engine.errors import EngineError
from engine.media_io import AUDIO_BANK_DIR, FLAG_PATH, FONTS_DIR, probe_media
from engine.outputs import ToolOutput
from engine.schemas.requests import ParamSpec

_ASPECT_MAP = {
    "9:16 (1080x1920)": (1080, 1920),
    "9:16 Preview (540x960)": (540, 960),
    "16:9 (1920x1080)": (1920, 1080),
    "1:1 (1080x1080)": (1080, 1080),
}


def _analyze_moments(clip_path: Path, cut_len: float, max_moments: int = 3) -> list[dict]:
    cap = cv2.VideoCapture(str(clip_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = total_frames / fps if fps > 0 else 0.0
    if duration < cut_len + 0.1:
        cap.release()
        if duration >= 0.4:
            return [{"clip": clip_path, "start": 0.0, "duration": round(duration, 2), "motion": 1.0, "hist": None}]
        return []

    step = max(1, int(fps * 0.5))
    samples: list[tuple[float, float, np.ndarray]] = []
    prev_gray = None
    idx = 0

    while True:
        if not cap.grab():
            break
        if idx % step == 0:
            ok, frame = cap.retrieve()
            if not ok or frame is None:
                break
            small = cv2.resize(frame, (160, 284))
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            motion = float(np.mean(cv2.absdiff(gray, prev_gray))) if prev_gray is not None else 0.0
            if float(np.mean(gray)) > 16.0:
                hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
                hist = cv2.calcHist([hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
                cv2.normalize(hist, hist)
                samples.append((idx / fps, motion, hist))
            prev_gray = gray
        idx += 1
    cap.release()

    if not samples:
        return []
    samples.sort(key=lambda x: x[1], reverse=True)
    chosen: list[dict] = []
    for t, motion, hist in samples:
        start = max(0.0, min(t - cut_len / 2.0, duration - cut_len))
        if any(abs(start - c["start"]) < cut_len * 0.85 for c in chosen):
            continue
        chosen.append(
            {
                "clip": clip_path,
                "start": round(start, 2),
                "duration": round(cut_len, 2),
                "motion": round(motion, 2),
                "hist": hist,
            }
        )
        if len(chosen) >= max_moments:
            break
    return chosen


def _pick_audio(folder: Path) -> Path | None:
    if not folder.exists():
        return None
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in {".wav", ".mp3", ".m4a"})
    return random.choice(files) if files else None


class CutRenderTool(BaseTool):
    name = "cut_render"
    label = "Smart Cut & Render"
    description = "Extract high-motion jump cuts, crop to target aspect, mix SFX/BGM, and burn optional flag/ASS captions."
    accepts = "video"
    produces = "video"
    params = [
        ParamSpec("cut_len", "Cut Length (s)", "slider", 1.5, min=0.5, max=4.0, step=0.1),
        ParamSpec(
            "aspect",
            "Aspect & Resolution",
            "choice",
            "9:16 (1080x1920)",
            choices=list(_ASPECT_MAP.keys()),
        ),
        ParamSpec("max_cuts", "Max Jump Cuts", "int", 8, min=1, max=25),
        ParamSpec("show_flag", "Top-Right Flag Overlay", "bool", True),
        ParamSpec("crf", "Quality (CRF)", "int", 20, min=15, max=30),
        ParamSpec("clips_dir", "Optional Clips Folder", "text", ""),
        ParamSpec("voiceover_path", "Optional Voiceover .mp3", "text", ""),
        ParamSpec("ass_path", "Optional Captions .ass", "text", ""),
        ParamSpec("bgm_path", "Optional BGM Track", "text", ""),
    ]

    def run(
        self,
        input_path: Path | None,
        params: dict[str, Any],
        ctx: ToolContext,
    ) -> ToolOutput:
        clips: list[Path] = []
        if params["clips_dir"].strip():
            cdir = Path(params["clips_dir"].strip()).expanduser().resolve()
            if not cdir.is_dir():
                raise EngineError(f"Clips directory not found: {cdir}")
            clips = sorted(cdir.glob("*.mp4"))
        if not clips and input_path is not None:
            clips = [input_path]
        if not clips:
            raise EngineError("Provide an input video or a valid clips_dir.")

        cut_len = float(params["cut_len"])
        max_cuts = int(params["max_cuts"])
        moments_per_clip = max_cuts if len(clips) == 1 else 1

        pool: list[dict] = []
        for clip in clips[:25]:
            pool.extend(_analyze_moments(clip, cut_len=cut_len, max_moments=moments_per_clip))
        if not pool:
            raise EngineError("No usable high-motion segments found in input video(s).")

        pool.sort(key=lambda x: x["motion"], reverse=True)
        selected = pool[:max_cuts]
        width, height = _ASPECT_MAP[params["aspect"]]

        seg_files: list[Path] = []
        cut_times: list[float] = []
        cursor = 0.0
        for idx, c in enumerate(selected):
            seg = ctx.work_dir / f"seg_{idx:03d}.mp4"
            vf = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps=30,setsar=1"
            proc = subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-ss", str(c["start"]),
                    "-t", str(c["duration"]),
                    "-i", str(c["clip"]),
                    "-an", "-vf", vf,
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", str(params["crf"]),
                    str(seg),
                ],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                raise EngineError(f"FFmpeg segment cut failed: {proc.stderr[-250:]}")
            seg_files.append(seg)
            if idx > 0:
                cut_times.append(cursor)
            cursor += c["duration"]

        concat_txt = ctx.work_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
        raw_vid = ctx.work_dir / "video_only.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(raw_vid)],
            capture_output=True,
            check=True,
        )

        # Build audio & overlay filter graph
        inputs = ["-i", str(raw_vid)]
        next_idx = 1
        mix_labels: list[str] = []
        filter_parts: list[str] = []

        voice_raw = params["voiceover_path"].strip()
        if voice_raw:
            vp = Path(voice_raw).expanduser().resolve()
            if not vp.exists():
                raise EngineError(f"Voiceover file not found: {vp}")
            inputs.extend(["-i", str(vp)])
            filter_parts.append(f"[{next_idx}:a]aresample=44100,volume=1.15[voice]")
            mix_labels.append("[voice]")
            next_idx += 1

        whoosh = _pick_audio(AUDIO_BANK_DIR / "sfx" / "whoosh")
        pop = _pick_audio(AUDIO_BANK_DIR / "sfx" / "pop")
        impact = _pick_audio(AUDIO_BANK_DIR / "sfx" / "impact")
        sfx_events: list[tuple[Path, int]] = []
        if whoosh:
            sfx_events.append((whoosh, 50))
        for i, t in enumerate(cut_times):
            if i % 3 == 0 and pop:
                sfx_events.append((pop, int(t * 1000)))
            elif i == len(cut_times) - 1 and impact:
                sfx_events.append((impact, int(t * 1000)))

        for sfx_path, delay_ms in sfx_events[:6]:
            inputs.extend(["-i", str(sfx_path)])
            lbl = f"[sfx{next_idx}]"
            filter_parts.append(f"[{next_idx}:a]aresample=44100,volume=0.35,adelay={delay_ms}|{delay_ms}{lbl}")
            mix_labels.append(lbl)
            next_idx += 1

        bgm_raw = params["bgm_path"].strip()
        bgm_path = Path(bgm_raw).expanduser().resolve() if bgm_raw else _pick_audio(AUDIO_BANK_DIR / "bgm")
        if bgm_path and bgm_path.exists():
            inputs.extend(["-stream_loop", "-1", "-i", str(bgm_path)])
            filter_parts.append(
                f"[{next_idx}:a]aresample=44100,volume=0.14,atrim=0:{cursor:.2f}[bgm]"
            )
            mix_labels.append("[bgm]")
            next_idx += 1

        if mix_labels:
            filter_parts.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[aout]")
        else:
            inputs.extend(["-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={cursor:.2f}"])
            filter_parts.append(f"[{next_idx}:a]acopy[aout]")
            next_idx += 1

        v_lbl = "[0:v]"
        if params["show_flag"] and FLAG_PATH.exists():
            inputs.extend(["-i", str(FLAG_PATH)])
            flag_w = max(48, int(width * 0.11))
            filter_parts.append(f"[{next_idx}:v]scale={flag_w}:-1[flag]")
            filter_parts.append(f"{v_lbl}[flag]overlay=W-w:0[vflag]")
            v_lbl = "[vflag]"
            next_idx += 1

        ass_raw = params["ass_path"].strip()
        if ass_raw:
            ass_p = Path(ass_raw).expanduser().resolve()
            if not ass_p.exists():
                raise EngineError(f"ASS subtitle file not found: {ass_p}")
            ass_esc = ass_p.as_posix().replace(":", r"\:")
            fonts_esc = FONTS_DIR.as_posix().replace(":", r"\:")
            filter_parts.append(f"{v_lbl}ass='{ass_esc}':fontsdir='{fonts_esc}'[vout]")
            v_lbl = "[vout]"
        else:
            filter_parts.append(f"{v_lbl}null[vout]")

        out_mp4 = ctx.work_dir / "rendered.mp4"
        proc = subprocess.run(
            [
                "ffmpeg", "-y",
                *inputs,
                "-filter_complex", ";".join(filter_parts),
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "fast", "-crf", str(params["crf"]),
                "-c:a", "aac", "-b:a", "192k", "-shortest",
                str(out_mp4),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not out_mp4.exists():
            raise EngineError(f"FFmpeg final render failed: {proc.stderr[-300:]}")

        meta = probe_media(out_mp4)
        meta["cuts"] = [
            {"clip": c["clip"].name, "start": c["start"], "duration": c["duration"], "motion": c["motion"]}
            for c in selected
        ]
        return ToolOutput.from_file(out_mp4, kind="video", mime="video/mp4", metadata=meta)
