"""Runtime settings loaded from environment variables and ``.env``."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VERIPEN_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM planner / judge
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str | None = None
    llm_api_base: str | None = None
    llm_temperature: float = 0.2
    llm_max_tokens: int = 900
    llm_tpm_limit: int = 0
    llm_rpm_limit: int = 0

    # HTTP probing
    request_timeout: float = 10.0
    max_response_chars: int = 8000
    follow_redirects: bool = True
    verify_tls: bool = False

    # Paths
    data_dir: Path = Path("data")
    results_dir: Path = Path("results")

    # Docker / WSL
    docker_bin: str = "docker"
    wsl_distro: str = "Ubuntu"

    # Logging
    log_level: str = "INFO"
    log_canaries: bool = True

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.results_dir.mkdir(parents=True, exist_ok=True)


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """Test helper: force settings to be re-read from the environment."""
    global _settings
    _settings = None
