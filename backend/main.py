"""FastAPI entrypoint for Video Tools Studio."""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

DESKTOP_APP_DIR = Path(__file__).resolve().parent.parent / "DesktopApp"
if str(DESKTOP_APP_DIR) not in sys.path:
    sys.path.insert(0, str(DESKTOP_APP_DIR))

from api.routes.health import router as health_router  # noqa: E402
from api.routes.tools import router as tools_router  # noqa: E402

app = FastAPI(title="Video Tools Studio API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Output-Kind", "X-Output-Ext", "X-Process-Ms", "X-Output-Meta"],
)
app.include_router(health_router, prefix="/api")
app.include_router(tools_router, prefix="/api")
