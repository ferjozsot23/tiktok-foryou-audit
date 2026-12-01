"""Runtime configuration, read from environment variables or a local ``.env`` file."""

from __future__ import annotations

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    """Settings for collection, transcription and classification.

    Variable names are case-insensitive (``LLM_BASE_URL`` or ``llm_base_url``).
    See ``.env.example`` for a template.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # TikTok web session used by the collection browser.
    session_id: str | None = None

    # Chat-completions endpoint (OpenAI-compatible, e.g. vLLM) that serves the classifier.
    llm_base_url: str | None = None
    llm_api_key: SecretStr = SecretStr("local")
    llm_model: str = "zai-org/GLM-5.3-Flash"
    # Optional: force the host of ``llm_base_url`` to resolve to this IP inside the process
    # (useful behind a VPN whose DNS returns an unreachable internal address).
    llm_public_ip: str | None = None

    # Optional remote Whisper server (SSH + Docker). When unset, transcription runs locally.
    whisper_server: str | None = None
    whisper_user: str | None = None
    whisper_container: str | None = None
