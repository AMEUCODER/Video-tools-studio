from __future__ import annotations

from fastapi import APIRouter, Depends

from api.dependencies import get_settings, get_video_engine
from engine.engine import Engine
from settings import Settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health(
    engine: Engine = Depends(get_video_engine),
    settings: Settings = Depends(get_settings),
) -> dict:
    return {
        "status": "ok",
        "tools": len(engine.list_tools()),
        "max_upload_mb": settings.max_upload_mb,
        "auth_required": bool(settings.auth_token),
    }
