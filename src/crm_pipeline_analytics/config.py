"""Env-based config; no secrets required. See .env.example."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .errors import ConfigError


def _int(env, name, default):
    raw = env.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc


@dataclass(frozen=True)
class Config:
    db_path: Path = Path("data/pipeline.sqlite3")
    host: str = "127.0.0.1"
    port: int = 8094
    log_level: str = "WARNING"
    stale_days: int = 14

    @classmethod
    def from_env(cls, env=None) -> "Config":
        env = os.environ if env is None else env
        cfg = cls(
            db_path=Path(env.get("CRM_DB", "data/pipeline.sqlite3")),
            host=env.get("CRM_HOST", "127.0.0.1"),
            port=_int(env, "CRM_PORT", 8094),
            log_level=env.get("CRM_LOG_LEVEL", "WARNING").upper(),
            stale_days=_int(env, "CRM_STALE_DAYS", 14),
        )
        if not (0 < cfg.port < 65536):
            raise ConfigError(f"CRM_PORT out of range: {cfg.port}")
        if cfg.stale_days < 0:
            raise ConfigError("CRM_STALE_DAYS cannot be negative")
        return cfg
