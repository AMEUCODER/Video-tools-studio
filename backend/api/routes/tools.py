"""Tools endpoints: GET /api/tools and POST /api/tools/{name}."""
from __future__ import annotations

import json
import time
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile

from api.dependencies import get_service, get_video_engine, require_auth
from engine.engine import Engine
from engine.errors import ToolNotFound
from services.video_service import VideoService

router = APIRouter(prefix="/tools", tags=["tools"], dependencies=[Depends(require_auth)])


@router.get("")
def list_tools(engine: Engine = Depends(get_video_engine)) -> list[dict[str, Any]]:
    return [info.to_dict() for info in engine.describe_tools()]


def _parse_params(raw: str) -> dict[str, Any]:
    try:
        params = json.loads(raw or "{}")
    except json.JSONDecodeError:
        raise HTTPException(400, "params must be valid JSON") from None
    if not isinstance(params, dict):
        raise HTTPException(400, "params must be a JSON object")
    return params


@router.post("/{name}")
def run_tool(
    name: str,
    file: UploadFile | None = File(default=None),
    params: str = Form("{}"),
    engine: Engine = Depends(get_video_engine),
    service: VideoService = Depends(get_service),
) -> Response:
    try:
        engine.registry.get(name)
    except ToolNotFound as exc:
        raise HTTPException(404, str(exc)) from None

    options = _parse_params(params)
    file_bytes = service.read_upload(file.file) if file is not None else None
    filename = file.filename if file is not None else None

    started = time.perf_counter()
    output = service.run(name, file_bytes, filename, options)
    elapsed_ms = round((time.perf_counter() - started) * 1000)

    return Response(
        content=output.data,
        media_type=output.mime,
        headers={
            "X-Output-Kind": output.kind,
            "X-Output-Ext": output.extension,
            "X-Process-Ms": str(elapsed_ms),
            "X-Output-Meta": service.metadata_header(output),
            "Cache-Control": "no-store",
        },
    )
