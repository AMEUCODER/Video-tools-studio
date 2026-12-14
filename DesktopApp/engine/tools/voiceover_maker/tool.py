"""Voiceover Maker tool — ElevenLabs Dan / edge-tts fallback + FFmpeg loudnorm & duration check."""
from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import requests

from engine.base_tool import BaseTool, ToolContext
from engine.errors import EngineError, ParamError
from engine.media_io import probe_media
from engine.outputs import ToolOutput
from engine.schemas.requests import ParamSpec


def tts_elevenlabs(script: str, out_mp3: Path, voice_id: str) -> bool:
    api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    if not api_key:
        return False
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"}
    body = {
        "text": script,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.45, "similarity_boost": 0.75},
    }
    resp = requests.post(url, headers=headers, json=body, timeout=60)
    if resp.status_code != 200:
        return False
    out_mp3.write_bytes(resp.content)
    return out_mp3.exists() and out_mp3.stat().st_size > 0


def tts_edge(script: str, out_mp3: Path, voice: str) -> None:
    import edge_tts

    async def _run() -> None:
        comm = edge_tts.Communicate(script, voice)
        await comm.save(str(out_mp3))

    asyncio.run(_run())


class VoiceoverMakerTool(BaseTool):
    name = "voiceover_maker"
    label = "Voiceover Maker"
    description = "Generate normalized .mp3 voiceover via ElevenLabs Dan or edge-tts with duration check."
    accepts = "none"
    produces = "audio"
    params = [
        ParamSpec("script", "Voiceover Script", "textarea", ""),
        ParamSpec(
            "provider",
            "TTS Provider",
            "choice",
            "auto (ElevenLabs -> edge-tts)",
            choices=["auto (ElevenLabs -> edge-tts)", "edge-tts", "elevenlabs"],
        ),
        ParamSpec("voice_id", "ElevenLabs Voice ID", "text", "9F4C8ztpNUmXkdDDbz3J"),
        ParamSpec(
            "edge_voice",
            "edge-tts Voice",
            "choice",
            "ar-SA-HamedNeural",
            choices=["ar-SA-HamedNeural", "ar-TN-HediNeural", "ar-EG-ShakirNeural", "en-US-AndrewNeural"],
        ),
        ParamSpec("normalize", "Loudness Normalize (FFmpeg)", "bool", True),
        ParamSpec("max_duration_sec", "Target Max Duration (s)", "slider", 30.0, min=15.0, max=60.0, step=1.0),
    ]

    def run(
        self,
        input_path: Path | None,
        params: dict[str, Any],
        ctx: ToolContext,
    ) -> ToolOutput:
        script = params["script"].strip()
        if not script:
            raise ParamError("Please enter a voiceover script.")

        out_mp3 = ctx.work_dir / "voiceover.mp3"
        prov_choice = params["provider"]
        used_provider = ""

        if prov_choice == "edge-tts":
            tts_edge(script, out_mp3, params["edge_voice"])
            used_provider = f"edge-tts ({params['edge_voice']})"
        elif prov_choice == "elevenlabs":
            if not tts_elevenlabs(script, out_mp3, params["voice_id"]):
                raise EngineError("ElevenLabs TTS failed or ELEVENLABS_API_KEY is not set.")
            used_provider = f"elevenlabs ({params['voice_id']})"
        else:
            if tts_elevenlabs(script, out_mp3, params["voice_id"]):
                used_provider = f"elevenlabs ({params['voice_id']})"
            else:
                tts_edge(script, out_mp3, params["edge_voice"])
                used_provider = f"edge-tts ({params['edge_voice']})"

        if params["normalize"]:
            norm_mp3 = ctx.work_dir / "voiceover_norm.mp3"
            proc = subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(out_mp3),
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "192k",
                    str(norm_mp3),
                ],
                capture_output=True,
            )
            if proc.returncode == 0 and norm_mp3.exists() and norm_mp3.stat().st_size > 0:
                shutil.move(str(norm_mp3), str(out_mp3))

        meta = probe_media(out_mp3)
        dur = float(meta.get("duration", 0.0))
        meta["provider"] = used_provider
        meta["over_limit"] = dur > float(params["max_duration_sec"])
        return ToolOutput.from_file(out_mp3, kind="audio", mime="audio/mpeg", metadata=meta)
