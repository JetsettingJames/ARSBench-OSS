"""Configuration settings for ARSBench API."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Supabase
    supabase_url: str = ""
    supabase_key: str = ""  # Service role key for full access
    supabase_anon_key: str = ""  # Anon key for public read

    # Admin authentication
    admin_token: str = ""

    # OpenAI (for running benchmarks)
    openai_api_key: str = ""

    # Application settings
    app_name: str = "ARSBench API"
    debug: bool = False
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
    ]

    # Benchmark defaults
    default_trials: int = 3
    default_intensities: list[float] = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"  # Ignore extra fields from .env (e.g., AWS settings)


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
