"""Voiceover Scripter tool — SKILL.md + profile YAML + optional keyframe/Whisper -> hook-first JSON."""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import requests
import yaml

from engine.base_tool import BaseTool, ToolContext
from engine.errors import EngineError, ModelUnavailable
from engine.media_io import PROFILES_DIR
from engine.outputs import ToolOutput
from engine.schemas.requests import ParamSpec


def _transcribe_ref(video_path: Path) -> str:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise ModelUnavailable("faster-whisper is not installed.") from exc

    proc = subprocess.run(
        ["ffmpeg", "-y", "-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
        capture_output=True,
        check=True,
    )
    audio_np = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(audio_np, beam_size=1)
    return " ".join(seg.text.strip() for seg in segments).strip()


def _sample_keyframe(video_path: Path) -> str | None:
    cap = cv2.VideoCapture(str(video_path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    if total > 0:
        cap.set(cv2.CAP_PROP_POS_FRAMES, total // 2)
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        return None
    h, w = frame.shape[:2]
    scale = min(1.0, 512.0 / max(h, w))
    if scale < 1.0:
        frame = cv2.resize(frame, (int(w * scale), int(h * scale)))
    ok_enc, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
    return base64.b64encode(buf.tobytes()).decode("ascii") if ok_enc else None


def call_gemini_script(prompt: str, images_b64: list[str]) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ModelUnavailable("GEMINI_API_KEY is missing. Set it in .env to run Voiceover Scripter.")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

    parts: list[dict[str, Any]] = [{"text": prompt}]
    for b64 in images_b64:
        parts.append({"inlineData": {"mimeType": "image/jpeg", "data": b64}})

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"temperature": 0.65, "responseMimeType": "application/json"},
    }
    for attempt in range(3):
        resp = requests.post(url, json=payload, timeout=60)
        if resp.status_code in {429, 500, 503} and attempt < 2:
            time.sleep(2 ** (attempt + 1))
            continue
        if resp.status_code != 200:
            raise EngineError(f"Gemini API error {resp.status_code}: {resp.text[:250]}")
        raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I)
        return json.loads(raw)
    raise EngineError("Gemini failed after retries.")


class VoiceoverScriptTool(BaseTool):
    name = "voiceover_script"
    label = "Voiceover Scripter"
    description = "Generate hook-first Shorts script, curiosity title, and tags using SKILL.md + profile YAML."
    accepts = "none"
    produces = "json"
    params = [
        ParamSpec("handle", "Creator @handle", "text", "boussaid.dali"),
        ParamSpec("topic", "Topic / Facts Brief", "textarea", ""),
        ParamSpec("gender", "Subject Gender", "choice", "man", choices=["man", "woman"]),
        ParamSpec("profile", "Profile YAML", "choice", "coachme3za", choices=["coachme3za", "calisthenics_en"]),
        ParamSpec("use_ref_whisper", "Transcribe Uploaded Video First", "bool", False),
    ]

    def run(
        self,
        input_path: Path | None,
        params: dict[str, Any],
        ctx: ToolContext,
    ) -> ToolOutput:
        handle = params["handle"].strip().lstrip("@") or "creator"
        prof_path = PROFILES_DIR / f"{params['profile']}.yaml"
        prof = yaml.safe_load(prof_path.read_text(encoding="utf-8")) if prof_path.exists() else {}
        if ctx.skill_path.exists():
            skill_md = ctx.skill_path.read_text(encoding="utf-8")
        elif (ctx.skill_path.parent / "SKILL.example.md").exists():
            skill_md = (ctx.skill_path.parent / "SKILL.example.md").read_text(encoding="utf-8")
        else:
            skill_md = ""

        source_parts: list[str] = []
        if params["topic"].strip():
            source_parts.append(f"Topic / Facts:\n{params['topic'].strip()}")

        images_b64: list[str] = []
        if input_path is not None and input_path.exists():
            kf = _sample_keyframe(input_path)
            if kf:
                images_b64.append(kf)
            if params["use_ref_whisper"]:
                transcript = _transcribe_ref(input_path)
                if transcript:
                    source_parts.append(f"Reference Transcript:\n{transcript}")

        source_text = "\n\n".join(source_parts) or f"Instagram athlete @{handle}"
        hook_map = prof.get("hook", {})
        hook_opener = hook_map.get(params["gender"], "هذا الرجل" if params["gender"] == "man" else "هذه المرأة")
        subject_hint = "female athlete" if params["gender"] == "woman" else "male athlete"
        core_tags = prof.get("packaging", {}).get("core_tags", ["رياضة", "ترند", "اكسبلور"])

        tmpl = prof.get("prompt_template", "")
        if tmpl:
            prompt = tmpl.format(
                handle=handle,
                subject_hint=subject_hint,
                hook_opener=hook_opener,
                source_text=source_text,
                min_sec=prof.get("duration", {}).get("min_sec", 21),
                max_sec=prof.get("duration", {}).get("max_sec", 30),
                target_words_min=prof.get("duration", {}).get("target_words_min", 50),
                target_words_max=prof.get("duration", {}).get("target_words_max", 75),
                core_tags_json=json.dumps(core_tags, ensure_ascii=False),
                skill_excerpt=skill_md[:2000],
            )
        else:
            prompt = (
                f"Write a Shorts script for @{handle} starting with '{hook_opener}'. "
                f"Return JSON with keys title, script, tags.\n\n{source_text}"
            )

        data = call_gemini_script(prompt, images_b64)
        script_text = str(data.get("script", "")).strip()
        result = {
            "handle": handle,
            "profile": params["profile"],
            "title": str(data.get("title", "")).strip(),
            "description": f"(@{handle}) via instagram",
            "tags": data.get("tags") or core_tags,
            "script": script_text,
            "word_count": len(script_text.split()),
            "keyframes_used": len(images_b64),
        }
        raw_bytes = json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8")
        return ToolOutput(
            kind="json",
            mime="application/json",
            extension="json",
            data=raw_bytes,
            metadata={"word_count": result["word_count"], "keyframes_used": len(images_b64)},
        )
