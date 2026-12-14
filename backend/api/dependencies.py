"""Shared FastAPI dependencies."""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException

from engine.engine import Engine, get_engine
from services.video_service import VideoService
from settings import Settings

_settings = Settings()
_service: VideoService | None = None


def get_settings() -> Settings:
    return _settings


def get_video_engine() -> Engine:
    return get_engine()


def get_service(engine: Engine = Depends(get_video_engine)) -> VideoService:
    global _service
    if _service is None:
        _service = VideoService(engine, _settings)
    return _service


def require_auth(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    if not settings.auth_token:
        return
    if authorization != f"Bearer {settings.auth_token}":
        raise HTTPException(401, "Missing or invalid Bearer token")
