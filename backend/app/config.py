"""Runtime configuration. Secrets come from the environment, never from source."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    environment: str = "development"  # development | test | production
    database_url: str = "sqlite:///./dellivery.db"
    tms_base_url: str = "https://d2fx6o52qv8n2b.cloudfront.net"
    tms_api_key: str = ""
    enable_eval_api: bool = False
    llm_provider: str = "auto"  # auto | deterministic | gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    confidence_escalation_threshold: float = 0.55
    operator_api_key: str = ""  # Required in production unless public_demo_mode allows safe demo actions
    public_demo_mode: bool = False  # Set true ONLY for public judge walkthrough deployments
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"
    ops_desk_name: str = "Dellivery NDR desk"
    # Labelled public-price estimates. Not a bill.
    gemini_input_usd_per_million: float = 0.10
    gemini_output_usd_per_million: float = 0.40
    usd_to_inr: float = 84.0
    tms_rate_limit: int = 30
    tms_rate_window_seconds: float = 60.0
    tms_max_retries: int = 3

    model_config = SettingsConfigDict(env_file=str(ENV_FILE), extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
