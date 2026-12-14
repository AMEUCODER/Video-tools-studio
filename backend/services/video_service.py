"""Service layer bridging FastAPI uploads and the DesktopApp video engine."""
from __future__ import annotations

import json
import tempfile
import threading
from pathlib import Path
from typing import Any, BinaryIO

from fastapi import HTTPException

from engine.engine import Engine
from engine.errors import EngineError, ModelUnavailable, ParamError, ToolNotFound
from engine.outputs import ToolOutput
from settings import Settings


class VideoService:
    def __init__(self, engine: Engine, settings: Settings) -> None:
        self.engine = engine
        self.settings = settings
        self._slots = threading.BoundedSemaphore(settings.max_concurrent)

    def read_upload(self, stream: BinaryIO) -> bytes:
        limit = self.settings.max_upload_bytes
        data = bytearray()
        while chunk := stream.read(1 << 20):
            data += chunk
            if len(data) > limit:
                raise HTTPException(413, f"File exceeds {self.settings.max_upload_mb} MB limit")
        if not data:
            raise HTTPException(400, "Uploaded file is empty")
        return bytes(data)

    def run(
        self,
        tool: str,
        file_bytes: bytes | None,
        filename: str | None,
        params: dict[str, Any],
    ) -> ToolOutput:
        if not self._slots.acquire(timeout=self.settings.queue_timeout_s):
            raise HTTPException(503, "Server is busy. Try again in a moment.")
        try:
            if file_bytes is not None:
                suffix = Path(filename or "input.mp4").suffix or ".mp4"
                with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tf:
                    tf.write(file_bytes)
                    tmp_path = Path(tf.name)
                try:
                    return self.engine.run(tool, tmp_path, params)
                finally:
                    tmp_path.unlink(missing_ok=True)
            return self.engine.run(tool, None, params)
        except ToolNotFound as exc:
            raise HTTPException(404, str(exc)) from None
        except ParamError as exc:
            raise HTTPException(422, str(exc)) from None
        except ModelUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        except EngineError as exc:
            raise HTTPException(400, str(exc)) from None
        finally:
            self._slots.release()

    @staticmethod
    def metadata_header(output: ToolOutput) -> str:
        return json.dumps(output.metadata, ensure_ascii=False)
