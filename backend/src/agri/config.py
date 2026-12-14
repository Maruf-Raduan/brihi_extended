"""Settings, read from environment variables / .env (see .env.example)."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # PostgreSQL (docker-compose publishes the container's 5432 on host port 5433)
    database_url: str = "postgresql://agri:agri@localhost:5433/agri"
    db_pool_min: int = 1
    db_pool_max: int = 10

    # CORS: browser origins allowed to call the API (comma separated). The web frontend runs on :3000 in dev.
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Auth
    jwt_secret: str = "change-me-in-production-use-32+-random-bytes"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    # Gemini (chat + embeddings). Model names are configurable; check them against Google's current list.
    google_api_key: str = Field(default="", description="Gemini API key (GOOGLE_API_KEY)")
    gemini_chat_model: str = "gemini-3.5-flash"
    gemini_live_model: str = "gemini-3.8-live"  # voice call
    gemini_tts_model: str = "gemini-3.8-flash-lite-tts"
    gemini_embedding_model: str = "gemini-embedding-001"
    # 'gemini' for real runs; 'hash' = deterministic offline embedding, for tests and demos only
    embedding_provider: str = "gemini"

    # Chroma
    chroma_path: str = "var/chroma"
    chroma_collection: str = "agri_kb"

    # Weather (Open-Meteo)
    open_meteo_forecast_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_archive_url: str = "https://archive-api.open-meteo.com/v1/archive"
    weather_timeout_s: float = 20.0
    # 'openmeteo' = live (the app); 'stored' = the 2015-2025 data in weather_daily (reproducible research replays)
    weather_source: str = "openmeteo"
    stored_weather_max_km: float = 10.0

    # Agent
    agent_max_steps: int = 6

    # Optional Redis cache for weather, satellite and speech answers, e.g. redis://redis:6379/0. Empty = no cache.
    redis_url: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
