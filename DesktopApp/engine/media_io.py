"""Media probing, paths, and FFmpeg helpers shared by video tools."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

DESKTOP_APP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = DESKTOP_APP_DIR.parent
load_dotenv(REPO_ROOT / ".env")
load_dotenv(DESKTOP_APP_DIR / ".env")

ASSETS_DIR = DESKTOP_APP_DIR / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
AUDIO_BANK_DIR = ASSETS_DIR / "audio"
FLAG_PATH = ASSETS_DIR / "palestine_flag.png"
PROFILES_DIR = DESKTOP_APP_DIR / "profiles"


def get_skill_path() -> Path:
    env_skill = os.getenv("VIDEO_STUDIO_SKILL_PATH", "").strip()
    if env_skill:
        return Path(env_skill).expanduser().resolve()
    return REPO_ROOT / "SKILL.md"


def get_out_root() -> Path:
    env_out = os.getenv("VIDEO_STUDIO_OUT_DIR", "").strip()
    if env_out:
        return Path(env_out).expanduser().resolve()
    return REPO_ROOT / "out"


def probe_media(path: Path) -> dict[str, Any]:
    """Return width, height, duration, fps, and audio presence via ffprobe."""
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,width,height,r_frame_rate",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return {"duration": 0.0, "width": 0, "height": 0, "has_audio": False}
    try:
        info = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"duration": 0.0, "width": 0, "height": 0, "has_audio": False}

    dur = float(info.get("format", {}).get("duration") or 0.0)
    width = 0
    height = 0
    has_audio = False
    for stream in info.get("streams", []):
        ctype = stream.get("codec_type")
        if ctype == "video" and not width:
            width = int(stream.get("width") or 0)
            height = int(stream.get("height") or 0)
        elif ctype == "audio":
            has_audio = True
    return {
        "duration": round(dur, 2),
        "width": width,
        "height": height,
        "has_audio": has_audio,
    }
