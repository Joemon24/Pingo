import os
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load .env so Pydantic AI can read GROQ_API_KEY.
load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    google_client_id: str = ""
    google_client_secret: str = ""
    google_refresh_token: str = ""
    google_redirect_uri: str = ""
    database_url: str = ""
    classifier_model: str = "groq:openai/gpt-oss-20b"
    agent_model: str = "groq:openai/gpt-oss-120b"
    dry_run: bool = True
    delivery_enabled: bool = False
    poll_interval_seconds: int = Field(default=60, ge=1, le=3600)
    dashboard_username: str = "admin"
    dashboard_password: str = ""
    metrics_host: str = "127.0.0.1"
    metrics_port: int = Field(default=9100, ge=1, le=65535)

    def validate_runtime(self) -> None:
        """Validate the supported draft-only service without exposing input values."""
        if not self.dry_run or self.delivery_enabled:
            raise ValueError("Only draft-only mode is supported: DRY_RUN=true and DELIVERY_ENABLED=false")
        required = (
            self.google_client_id, self.google_client_secret, self.google_refresh_token,
            self.database_url, os.getenv("GROQ_API_KEY", ""),
            self.dashboard_username, self.dashboard_password,
            self.classifier_model, self.agent_model,
        )
        if not all(value.strip() for value in required):
            raise ValueError("Required service configuration is missing")
        if not 1 <= self.poll_interval_seconds <= 3600:
            raise ValueError("POLL_INTERVAL_SECONDS must be between 1 and 3600")
        try:
            url = urlsplit(self.database_url)
            valid = url.scheme in {"postgres", "postgresql"} and bool(url.hostname)
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("DATABASE_URL must be a PostgreSQL connection URL")

settings = Settings()
