"""Configuration for Supabase integration."""

from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict


class SupabaseConfig(BaseSettings):
    """Configuration for Supabase integration."""

    supabase_url: str = ""
    supabase_key: str = ""  # Service role key

    model_config = SettingsConfigDict(
        env_prefix="",
        case_sensitive=False,
        extra="ignore",
    )

    def is_configured(self) -> bool:
        """Check if Supabase is configured."""
        return bool(self.supabase_url and self.supabase_key)

    def get_client(self) -> Any | None:
        """
        Get Supabase client if configured.

        Returns:
            Supabase client instance or None if not configured
        """
        if not self.is_configured():
            return None

        try:
            from supabase import create_client

            return create_client(self.supabase_url, self.supabase_key)
        except ImportError:
            # Supabase not installed
            return None
        except Exception:
            # Configuration error
            return None


def get_supabase_config() -> SupabaseConfig:
    """Get Supabase configuration from environment."""
    return SupabaseConfig()
