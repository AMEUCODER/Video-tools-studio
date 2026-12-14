"""Add Captions tool — local faster-whisper + script alignment + ASS generation + optional burn-in."""
from __future__ import annotations

import difflib
import re
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from engine.base_tool import BaseTool, ToolContext
from engine.errors import EngineError, ModelUnavailable
from engine.media_io import FONTS_DIR, probe_media
from engine.outputs import ToolOutput
from engine.schemas.requests import ParamSpec


def _fmt_ass(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def align_words_to_script(words: list[dict], script_text: str) -> list[dict]:
    raw = (script_text or "").strip()
    if not raw or not words:
        return words
    tokens = [t for t in re.split(r"\s+", raw) if t]
    if not tokens:
        return words
    clean_s = [re.sub(r"[.،؟!]+$", "", t) for t in tokens]
    clean_w = [re.sub(r"[.،؟!]+$", "", w["word"]) for w in words]
    sm = difflib.SequenceMatcher(None, clean_w, clean_s)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or (tag == "replace" and (i2 - i1) == (j2 - j1)):
            for wi, sj in zip(range(i1, i2), range(j1, j2)):
                words[wi]["word"] = tokens[sj]
    return words


def transcribe_words(media_path: Path, language: str = "ar") -> list[dict]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise ModelUnavailable("faster-whisper is not installed.") from exc

    proc = subprocess.run(
        ["ffmpeg", "-y", "-i", str(media_path), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
        capture_output=True,
        check=True,
    )
    audio_np = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    model = WhisperModel("small", device="cpu", compute_type="int8")
    kw = {"word_timestamps": True, "beam_size": 1}
    if language != "auto":
        kw["language"] = language
    segments, _ = model.transcribe(audio_np, **kw)
    words: list[dict] = []
    for seg in segments:
        for w in getattr(seg, "words", []) or []:
            txt = (w.word or "").strip()
            if txt:
                words.append({"word": txt, "start": float(w.start), "end": float(w.end)})
    return words


class AddCaptionsTool(BaseTool):
    name = "add_captions"
    label = "Add Captions"
    description = "Transcribe audio/video with faster-whisper, spell-correct against script, and burn or export .ass captions."
    accepts = "video"
    produces = "video"
    params = [
        ParamSpec("script_text", "Optional Reference Script (spell-correction)", "textarea", ""),
        ParamSpec("language", "Language", "choice", "ar", choices=["ar", "en", "auto"]),
        ParamSpec("font_name", "Font Name", "text", "Tajawal ExtraBold"),
        ParamSpec("font_size", "Font Size", "int", 74, min=32, max=120),
        ParamSpec("stroke", "Outline Thickness (px)", "int", 2, min=0, max=8),
        ParamSpec("margin_v", "Bottom Margin (px)", "int", 420, min=60, max=900),
        ParamSpec("max_words_per_chunk", "Words per Chunk", "int", 3, min=1, max=6),
        ParamSpec("burn_into_video", "Burn Subtitles into Video", "bool", True),
    ]

    def run(
        self,
        input_path: Path | None,
        params: dict[str, Any],
        ctx: ToolContext,
    ) -> ToolOutput:
        if input_path is None:
            raise EngineError("Add Captions requires an input video or audio file.")

        words = transcribe_words(input_path, language=params["language"])
        if not words:
            raise EngineError("Whisper returned no word timestamps from the input media.")

        aligned = align_words_to_script(words, params["script_text"])
        max_w = int(params["max_words_per_chunk"])
        chunks: list[dict[str, Any]] = []
        buf: list[dict] = []
        for w in aligned:
            buf.append(w)
            if w["word"].endswith((".", "،", "؟", "!")) or len(buf) >= max_w:
                txt = " ".join(re.sub(r"[.،]+$", "", x["word"]) for x in buf).strip()
                if txt:
                    chunks.append(
                        {"start": buf[0]["start"], "end": max(buf[-1]["end"], buf[0]["start"] + 0.35), "text": txt}
                    )
                buf = []
        if buf:
            txt = " ".join(re.sub(r"[.،]+$", "", x["word"]) for x in buf).strip()
            if txt:
                chunks.append(
                    {"start": buf[0]["start"], "end": max(buf[-1]["end"], buf[0]["start"] + 0.35), "text": txt}
                )

        ass_path = ctx.work_dir / "captions.ass"
        header = (
            "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\n\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Default,{params['font_name']},{params['font_size']},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
            f"-1,0,0,0,100,100,0,0,1,{params['stroke']},0,2,60,60,{params['margin_v']},1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )
        events = [
            f"Dialogue: 0,{_fmt_ass(c['start'])},{_fmt_ass(c['end'])},Default,,0,0,0,,{c['text']}"
            for c in chunks
        ]
        ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8-sig")
        ass_bytes = ass_path.read_bytes()

        info = probe_media(input_path)
        has_video = info.get("width", 0) > 0
        if not params["burn_into_video"] or not has_video:
            return ToolOutput(
                kind="subtitles",
                mime="text/plain; charset=utf-8",
                extension="ass",
                data=ass_bytes,
                metadata={"chunk_count": len(chunks), "word_count": len(aligned)},
                file_path=ass_path,
            )

        out_mp4 = ctx.work_dir / "captioned.mp4"
        ass_esc = ass_path.as_posix().replace(":", r"\:")
        fonts_esc = FONTS_DIR.as_posix().replace(":", r"\:")
        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(input_path),
                "-vf", f"ass='{ass_esc}':fontsdir='{fonts_esc}'",
                "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                "-c:a", "copy",
                str(out_mp4),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not out_mp4.exists():
            raise EngineError(f"FFmpeg caption burn-in failed: {proc.stderr[-300:]}")

        out_meta = probe_media(out_mp4)
        out_meta["chunk_count"] = len(chunks)
        return ToolOutput.from_file(
            out_mp4,
            kind="video",
            mime="video/mp4",
            metadata=out_meta,
            extra_files={"captions.ass": ass_bytes},
        )
