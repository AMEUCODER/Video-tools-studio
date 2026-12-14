# Video Tools Studio

One Python video engine, three front doors (modeled directly on `image_tools_studio`).

| Folder | What it is |
|---|---|
| `DesktopApp/` | The auto-discovering video engine (`engine/`) and CLI (`toolbox.py`) |
| `backend/` | FastAPI service exposing the same engine at `/api` |
| `frontend/` | React + TypeScript web studio |

## Included Tools (`DesktopApp/engine/tools/`)

- **`upscale`** — FFmpeg Lanczos/Bicubic/Spline resolution upscaling (`2x`, `1080x1920`, `1920x1080`, `4K`) + denoise & unsharp
- **`cut_render`** — OpenCV high-motion + HSV similarity jump-cut planner & FFmpeg `9:16` / `16:9` / `1:1` renderer with SFX, BGM, flag overlay & ASS burn-in
- **`voiceover_script`** — Hook-first Shorts scripter using `SKILL.md` + `profiles/*.yaml` + optional keyframes / local Whisper
- **`voiceover_maker`** — ElevenLabs Dan / `edge-tts` voiceover `.mp3` generator with FFmpeg EBU R128 `loudnorm` & duration check
- **`add_captions`** — Local `faster-whisper` (CPU `int8`) + `difflib` script spell-correction + sentence-split `.ass` subtitles (export or burn-in)
- **`ig_downloader`** — `@handle` or Reel URLs downloader & view-ranker (`out/<handle>/` + `metadata.json`)
- **`feed_skill`** — View or append new production rules, benchmarks, and learnings directly into `SKILL.md`

## Run locally

```bash
pip install -r backend/requirements.txt
cp .env.example .env
cp SKILL.example.md SKILL.md   # personal SKILL.md is gitignored
python dev.py        # backend http://127.0.0.1:8000 + web app http://localhost:5173
```

Or use the engine CLI directly:

```bash
cd DesktopApp
python toolbox.py list
python toolbox.py try feed_skill
python toolbox.py try upscale clip.mp4 --params '{"scale": "1080x1920"}'
python toolbox.py new "Trim Silence"   # scaffolds a new auto-discovered tool
```

## Tests

```bash
cd DesktopApp && pytest tests -v
cd frontend && npm run typecheck
```
