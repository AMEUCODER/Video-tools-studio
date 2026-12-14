"""Backend configuration loaded from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    max_upload_mb: int = int(os.getenv("VIDEO_STUDIO_MAX_UPLOAD_MB", "250"))
    max_concurrent: int = int(os.getenv("VIDEO_STUDIO_MAX_CONCURRENT", "2"))
    queue_timeout_s: float = float(os.getenv("VIDEO_STUDIO_QUEUE_TIMEOUT_S", "30"))
    auth_token: str = os.getenv("VIDEO_STUDIO_TOKEN", "").strip()

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024
