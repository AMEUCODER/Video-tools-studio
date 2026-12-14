"""FastAPI endpoint tests for Video Tools Studio."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

if importlib.util.find_spec("fastapi") is None:
    pytest.skip("fastapi not installed in this environment", allow_module_level=True)

from fastapi.testclient import TestClient  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import app  # noqa: E402


def test_health_and_tools_list():
    client = TestClient(app)
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["tools"] == 7

    r_tools = client.get("/api/tools")
    assert r_tools.status_code == 200
    names = {t["name"] for t in r_tools.json()}
    assert "upscale" in names
    assert "feed_skill" in names
