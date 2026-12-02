from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SAVGTRACKER_",
        env_file=".env",
        extra="ignore",
    )

    database_url: str = "postgresql+asyncpg://savgtracker:savgtracker@localhost:5432/savgtracker"
    app_name: str = "SAVG Tracker"
    app_version: str = "0.1.0"
    timezone: str = "Europe/Lisbon"
    ingress_only: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
