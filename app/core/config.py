from datetime import timedelta, timezone
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "Stock Pro API"
API_PREFIX = "/api"
INDIA_TIME = timezone(timedelta(hours=5, minutes=30))

# All tables live in this Postgres schema, inside Supabase's main database.
DB_SCHEMA = "stock_pro"

# The Vite dev server (stock_pro).
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", "https://rakeshsinghkushwah990-sudo.github.io"]

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Private values, read from environment variables or the .env file."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: SecretStr

    # Optional: only the price history and quotes APIs need this.
    breeze_api_key: SecretStr = SecretStr("")
    # Optional: only the quotes API needs this, to sign its requests.
    breeze_secret_key: SecretStr = SecretStr("")


settings = Settings()
