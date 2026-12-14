"""Validate and fill defaults for tool parameters using ParamSpec definitions."""
from __future__ import annotations

from typing import Any

from engine.errors import ParamError
from engine.schemas.requests import ParamSpec


def validate_params(specs: list[ParamSpec], raw: dict[str, Any] | None) -> dict[str, Any]:
    """Return a clean dict with every spec key filled and validated."""
    given = dict(raw or {})
    clean: dict[str, Any] = {}

    for spec in specs:
        val = given.get(spec.name, spec.default)

        if spec.kind == "bool":
            if isinstance(val, str):
                val = val.strip().lower() in {"1", "true", "yes", "on"}
            else:
                val = bool(val)
        elif spec.kind == "int":
            try:
                val = int(val)
            except (TypeError, ValueError) as exc:
                raise ParamError(f"Parameter '{spec.name}' must be an integer.") from exc
            if spec.min is not None and val < int(spec.min):
                raise ParamError(f"Parameter '{spec.name}' must be >= {int(spec.min)}.")
            if spec.max is not None and val > int(spec.max):
                raise ParamError(f"Parameter '{spec.name}' must be <= {int(spec.max)}.")
        elif spec.kind == "slider":
            try:
                val = float(val)
            except (TypeError, ValueError) as exc:
                raise ParamError(f"Parameter '{spec.name}' must be a number.") from exc
            if spec.min is not None and val < float(spec.min):
                raise ParamError(f"Parameter '{spec.name}' must be >= {spec.min}.")
            if spec.max is not None and val > float(spec.max):
                raise ParamError(f"Parameter '{spec.name}' must be <= {spec.max}.")
        elif spec.kind == "choice":
            val = str(val)
            if spec.choices and val not in spec.choices:
                raise ParamError(
                    f"Parameter '{spec.name}' must be one of {spec.choices}, got {val!r}."
                )
        elif spec.kind in {"text", "textarea"}:
            val = "" if val is None else str(val)

        clean[spec.name] = val

    return clean
