"""Typed exceptions raised by the video engine and turned into HTTP errors by the API."""
from __future__ import annotations


class EngineError(Exception):
    """Base error for all engine failures."""


class ToolNotFound(EngineError):
    """Raised when a requested tool is not registered."""


class ParamError(EngineError):
    """Raised when tool parameters fail validation."""


class ModelUnavailable(EngineError):
    """Raised when an optional local model or API key is missing."""
