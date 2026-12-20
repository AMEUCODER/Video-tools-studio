# Video Tools Studio

**Video Tools Studio** is a modular, local-first video production & Shorts automation studio built around a single auto-discovering Python video engine (`DesktopApp/engine/`) and three front doors: a **Desktop App**, a **FastAPI backend**, and a **React + TypeScript web studio**.

Every tool you add under `DesktopApp/engine/tools/` is automatically discovered by the Desktop GUI, the CLI toolbox, the REST API (`/api/tools`), and the web UI—no boilerplate wiring required.

---

## Screenshots

### Local Hosted Web App (`http://localhost:5173`)

| Dark Theme (`Smart Cut & Render`) | Light Theme (`Voiceover Scripter`) |
|---|---|
| ![Web App Dark Theme](docs/screenshots/web-dark.png) | ![Web App Light Theme](docs/screenshots/web-light.png) |

### Desktop App (`DesktopApp/run_desktop.py`)

| Smart Cut & Render | Feed Skill Info (`SKILL.md`) |
|---|---|
| ![Desktop App Smart Cut & Render](docs/screenshots/desktop-cut-render.png) | ![Desktop App Feed Skill Info](docs/screenshots/desktop-feed-skill.png) |

---

## Architecture

| Folder | What it is |
|---|---|
| `DesktopApp/` | Shared Python video engine (`engine/`), Desktop GUI (`run_desktop.py`), and CLI (`toolbox.py`) |
| `backend/` | FastAPI service exposing the engine at `/api/health` and `/api/tools/{name}` |
| `frontend/` | React + TypeScript studio UI (dark/light themes, dynamic parameter inspector) |

---

## Step-by-Step Setup & How to Run

### 1. Prerequisites
- **Python 3.11+**
- **FFmpeg** (with `libass` / `fontconfig` on your `PATH`)
- **Node.js 18+** (only needed for the local web UI)

### 2. Clone & Configure
```bash
git clone https://github.com/AMEUCODER/Video-tools-studio.git
cd Video-tools-studio

# Install Python dependencies
pip install -r backend/requirements.txt

# Configure your API keys (Gemini / ElevenLabs)
cp .env.example .env

# Create your private local SKILL.md from the example template (SKILL.md is gitignored)
cp SKILL.example.md SKILL.md
```

### 3. Run the Local Hosted Web App (Recommended)
```bash
python dev.py
```
- **Web App:** `http://localhost:5173`
- **Backend API:** `http://127.0.0.1:8000/api/health` (auto-reloads when you edit tools in `DesktopApp/`)
- First run automatically installs `frontend/` packages via `npm install`.

### 4. Run the Desktop App or CLI Toolbox
```bash
# Launch the Desktop GUI
python DesktopApp/run_desktop.py

# Or use the engine CLI directly
cd DesktopApp
python toolbox.py list
python toolbox.py try feed_skill
python toolbox.py try upscale path/to/video.mp4 --params '{"scale": "1080x1920"}'
```

### 5. Run with Docker (Optional)
```bash
docker compose up --build
# Web UI: http://localhost:8080  |  Backend API: http://localhost:8000
```

---

## Included Tools (`DesktopApp/engine/tools/`)

- **`upscale`** — FFmpeg Lanczos/Bicubic/Spline resolution upscaling (`2x`, `1080x1920`, `1920x1080`, `4K`) + optional `hqdn3d` denoise & `unsharp`
- **`cut_render`** — OpenCV high-motion + HSV similarity jump-cut planner & FFmpeg `9:16` / `16:9` / `1:1` renderer with SFX, BGM, flag overlay & ASS burn-in
- **`voiceover_script`** — Hook-first Shorts scripter using `SKILL.md` + `profiles/*.yaml` + optional keyframes / local Whisper
- **`voiceover_maker`** — ElevenLabs / `edge-tts` voiceover `.mp3` generator with FFmpeg EBU R128 `loudnorm` & duration check
- **`add_captions`** — Local `faster-whisper` (CPU `int8`) + `difflib` script spell-correction + sentence-split `.ass` subtitles (export or burn-in)
- **`ig_downloader`** — `@handle` or Reel URLs downloader & view-ranker (`out/<handle>/` + `metadata.json`)
- **`feed_skill`** — View or append new production rules, benchmarks, and learnings directly into `SKILL.md`
- **`wan_generate`** — Text-to-Video & Image-to-Video using `Wan-AI/Wan2.2-TI2V-5B` via Hugging Face Inference (`0 GB VRAM`, ideal for laptops; set `HF_TOKEN`) or optional local Diffusers GPU

---

## Add a New Tool

```bash
cd DesktopApp
python toolbox.py new "Trim Silence"
```
This scaffolds `DesktopApp/engine/tools/trim_silence/tool.py`. Define `params = [ParamSpec(...)]` and `run(...)` — it will appear automatically in the Desktop App, CLI, `/api/tools`, and Web UI.

---

## Tests

```bash
cd DesktopApp && pytest tests -v
cd frontend && npm run typecheck
```
