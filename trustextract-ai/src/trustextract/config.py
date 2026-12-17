"""Application settings loaded from environment variables / .env.

API keys are never hardcoded, never logged, and hidden from repr().
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Optional

from .exceptions import ConfigurationError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
VALID_PROVIDERS = ("mock", "anthropic", "openai")
VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


@dataclass(frozen=True)
class Settings:
    llm_provider: str = "mock"
    anthropic_api_key: str = field(default="", repr=False)
    openai_api_key: str = field(default="", repr=False)
    anthropic_model: str = "claude-sonnet-5-5"
    openai_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 60.0
    log_level: str = "INFO"
    log_file: Optional[Path] = None
    max_upload_mb: int = 20
    auto_approve_threshold: float = 0.90
    data_dir: Path = PROJECT_ROOT / "data"
    audit_dir: Path = PROJECT_ROOT / "data" / "audit"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def active_api_key(self) -> str:
        """Return the API key for the selected provider ('' for mock)."""
        if self.llm_provider == "anthropic":
            return self.anthropic_api_key
        if self.llm_provider == "openai":
            return self.openai_api_key
        return ""


def _resolve_path(value: str) -> Path:
    p = Path(value).expanduser()
    return p if p.is_absolute() else PROJECT_ROOT / p


def _get_float(env: Mapping[str, str], name: str, default: float,
               low: float, high: float) -> float:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ConfigurationError(f"{name} must be a number, got {raw!r}") from None
    if not (low <= value <= high):
        raise ConfigurationError(f"{name} must be between {low} and {high}, got {value}")
    return value


def _get_int(env: Mapping[str, str], name: str, default: int,
             low: int, high: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigurationError(f"{name} must be an integer, got {raw!r}") from None
    if not (low <= value <= high):
        raise ConfigurationError(f"{name} must be between {low} and {high}, got {value}")
    return value


def load_settings(env: Optional[Mapping[str, str]] = None,
                  use_dotenv: bool = True) -> Settings:
    """Build validated Settings.

    Pass `env` (a dict) in tests to avoid touching the real environment;
    set use_dotenv=False to skip reading a local .env file.
    """
    if env is None:
        if use_dotenv:
            from dotenv import load_dotenv
            load_dotenv(PROJECT_ROOT / ".env", override=False)
        env = os.environ

    provider = env.get("LLM_PROVIDER", "mock").strip().lower() or "mock"
    if provider not in VALID_PROVIDERS:
        raise ConfigurationError(
            f"LLM_PROVIDER must be one of {VALID_PROVIDERS}, got {provider!r}"
        )

    log_level = env.get("LOG_LEVEL", "INFO").strip().upper() or "INFO"
    if log_level not in VALID_LOG_LEVELS:
        raise ConfigurationError(
            f"LOG_LEVEL must be one of {VALID_LOG_LEVELS}, got {log_level!r}"
        )

    anthropic_key = env.get("ANTHROPIC_API_KEY", "").strip()
    openai_key = env.get("OPENAI_API_KEY", "").strip()
    if provider == "anthropic" and not anthropic_key:
        raise ConfigurationError(
            "LLM_PROVIDER=anthropic requires ANTHROPIC_API_KEY (or use LLM_PROVIDER=mock)"
        )
    if provider == "openai" and not openai_key:
        raise ConfigurationError(
            "LLM_PROVIDER=openai requires OPENAI_API_KEY (or use LLM_PROVIDER=mock)"
        )

    log_file_raw = env.get("LOG_FILE", "").strip()

    return Settings(
        llm_provider=provider,
        anthropic_api_key=anthropic_key,
        openai_api_key=openai_key,
        anthropic_model=env.get("ANTHROPIC_MODEL", "").strip() or "claude-sonnet-5-5",
        openai_model=env.get("OPENAI_MODEL", "").strip() or "gpt-4o-mini",
        llm_timeout_seconds=_get_float(env, "LLM_TIMEOUT_SECONDS", 60.0, 1.0, 600.0),
        log_level=log_level,
        log_file=_resolve_path(log_file_raw) if log_file_raw else None,
        max_upload_mb=_get_int(env, "MAX_UPLOAD_MB", 20, 1, 200),
        auto_approve_threshold=_get_float(env, "AUTO_APPROVE_THRESHOLD", 0.90, 0.0, 1.0),
        data_dir=_resolve_path(env.get("DATA_DIR", "").strip() or "data"),
        audit_dir=_resolve_path(env.get("AUDIT_DIR", "").strip() or "data/audit"),
    )
