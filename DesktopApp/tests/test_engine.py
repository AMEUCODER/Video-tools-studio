"""Tests for Video Tools Studio auto-discovered engine and all 7 tools."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
import pytest

from engine.engine import Engine
from engine.media_io import probe_media


def _make_mp4(path: Path, duration_sec: float = 2.5, width: int = 320, height: int = 568) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fps = 15
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), float(fps), (width, height))
    for i in range(int(duration_sec * fps)):
        frame = np.full((height, width, 3), (30, 70, 130), dtype=np.uint8)
        x = (i * 10) % (width - 60)
        y = (i * 15) % (height - 60)
        cv2.rectangle(frame, (x, y), (x + 50, y + 50), (240, 240, 240), -1)
        writer.write(frame)
    writer.release()
    return path


def _make_mp3(path: Path, duration_sec: float = 2.5) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration_sec}",
            "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "128k", str(path),
        ],
        capture_output=True,
        check=True,
    )
    return path


@pytest.fixture()
def studio_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    skill = tmp_path / "SKILL.md"
    skill.write_text(
        "# Skill\n\n## 7. Continuous Mastery & Quality Rules (Learned From Production Reviews)\n- Existing rule\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("VIDEO_STUDIO_SKILL_PATH", str(skill))
    monkeypatch.setenv("VIDEO_STUDIO_OUT_DIR", str(tmp_path / "out"))
    return tmp_path


def test_engine_discovers_all_seven_tools(studio_env):
    eng = Engine()
    assert eng.registry.failed == {}
    assert set(eng.list_tools()) == {
        "add_captions",
        "cut_render",
        "feed_skill",
        "ig_downloader",
        "upscale",
        "voiceover_maker",
        "voiceover_script",
        "wan_generate",
    }


def test_upscale_tool_real_ffmpeg(studio_env):
    eng = Engine()
    src = _make_mp4(studio_env / "in.mp4", duration_sec=1.5, width=180, height=320)
    out = eng.run("upscale", src, {"scale": "2x", "sharpen": 0.3})
    assert out.kind == "video"
    assert out.metadata["width"] == 360
    assert out.metadata["height"] == 640
    assert len(out.data) > 1000


def test_cut_render_tool_real_opencv_ffmpeg(studio_env):
    eng = Engine()
    src = _make_mp4(studio_env / "clip.mp4", duration_sec=3.0)
    vo = _make_mp3(studio_env / "vo.mp3", duration_sec=2.5)
    out = eng.run(
        "cut_render",
        src,
        {
            "cut_len": 1.0,
            "aspect": "9:16 Preview (540x960)",
            "max_cuts": 2,
            "voiceover_path": str(vo),
        },
    )
    assert out.kind == "video"
    assert out.metadata["width"] == 540
    assert out.metadata["height"] == 960
    assert len(out.metadata["cuts"]) == 2


def test_voiceover_script_tool_mocked_gemini(studio_env, monkeypatch):
    eng = Engine()
    src = _make_mp4(studio_env / "ref.mp4", duration_sec=1.5)
    monkeypatch.setattr(
        "engine.tools.voiceover_script.tool.call_gemini_script",
        lambda prompt, imgs: {
            "title": "هذا الرجل 🔥",
            "script": "هذا الرجل يتقن الكاليسثينيكس.",
            "tags": ["رياضة"],
        },
    )
    out = eng.run("voiceover_script", src, {"handle": "boussaid.dali", "topic": "planche"})
    assert out.kind == "json"
    data = json.loads(out.data.decode("utf-8"))
    assert data["title"].startswith("هذا الرجل")
    assert data["keyframes_used"] == 1


def test_voiceover_maker_tool_edge_fallback(studio_env, monkeypatch):
    eng = Engine()
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.setattr(
        "engine.tools.voiceover_maker.tool.tts_edge",
        lambda script, out_mp3, voice: _make_mp3(out_mp3, duration_sec=2.2),
    )
    out = eng.run("voiceover_maker", None, {"script": "هذا الرجل يتدرب."})
    assert out.kind == "audio"
    assert out.metadata["over_limit"] is False
    assert out.metadata["duration"] > 1.5


def test_add_captions_tool_burn_in_and_ass(studio_env, monkeypatch):
    eng = Engine()
    src = _make_mp4(studio_env / "clip.mp4", duration_sec=2.0)
    monkeypatch.setattr(
        "engine.tools.add_captions.tool.transcribe_words",
        lambda p, language="ar": [
            {"word": "هذا", "start": 0.0, "end": 0.4},
            {"word": "الرجل", "start": 0.4, "end": 0.9},
            {"word": "يتدرب.", "start": 0.9, "end": 1.6},
        ],
    )
    out = eng.run("add_captions", src, {"script_text": "هذا الرجل يتدرب.", "burn_into_video": True})
    assert out.kind == "video"
    assert "captions.ass" in out.extra_files
    assert "هذا الرجل يتدرب" in out.extra_files["captions.ass"].decode("utf-8-sig")


def test_ig_downloader_tool_urls_mode(studio_env, monkeypatch):
    eng = Engine()
    monkeypatch.setattr(
        "engine.tools.ig_downloader.tool.download_reels",
        lambda items, handle, out_dir, browser="none": [
            {"file": f"{handle}01.mp4", **items[0]}
        ],
    )
    out = eng.run(
        "ig_downloader",
        None,
        {
            "handle": "@boussaid.dali",
            "urls_text": "https://www.instagram.com/reel/ABC123/",
            "download_clips": True,
        },
    )
    payload = json.loads(out.data.decode("utf-8"))
    assert payload["handle"] == "boussaid.dali"
    assert payload["downloaded_count"] == 1


def test_feed_skill_tool_view_and_append(studio_env):
    eng = Engine()
    view = eng.run("feed_skill", None, {"rule_text": ""})
    assert "Existing rule" in view.data.decode("utf-8")

    updated = eng.run(
        "feed_skill",
        None,
        {"rule_title": "Audio Ducking", "rule_text": "Keep BGM at 14% under Dan voiceover."},
    )
    text = updated.data.decode("utf-8")
    assert "**Audio Ducking:** Keep BGM at 14% under Dan voiceover." in text


def test_wan_generate_tool_mocked_pipeline(studio_env, monkeypatch):
    eng = Engine()

    class FakeGenerator:
        def manual_seed(self, seed):
            return self

    class FakeTorch:
        @staticmethod
        def Generator(device="cpu"):
            return FakeGenerator()

    def fake_pipe(**_kwargs):
        class Out:
            frames = [[]]
        return Out()

    def fake_export(_frames, out_path, fps=24):
        _make_mp4(Path(out_path), duration_sec=1.5)

    monkeypatch.setattr(
        "engine.tools.wan_generate.tool._load_wan_pipeline",
        lambda **_kw: (fake_pipe, FakeTorch, lambda p: p, fake_export),
    )
    out = eng.run(
        "wan_generate",
        None,
        {"prompt": "A calisthenics athlete doing a planche on the beach", "seed": 42},
    )
    assert out.kind == "video"
    assert out.metadata["mode"] == "text-to-video"
    assert len(out.data) > 1000
