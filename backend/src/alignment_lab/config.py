from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    # App
    app_name: str = "Alignment Lab"
    environment: str = "development"
    debug: bool = False

    # Database
    database_url: str = "sqlite+aiosqlite:///./alignment_lab.db"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Encryption key for API keys (Fernet). Auto-generated if empty.
    encryption_key: str = ""

    # CORS
    cors_origins: list[str] = ["http://localhost:3000"]

    @property
    def is_sqlite(self) -> bool:
        return "sqlite" in self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
