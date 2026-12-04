from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables or apps/api/.env (see .env.example)."""
    model_config = SettingsConfigDict(env_file=".env", env_prefix="IC_", extra="ignore")

    database_url: str = "sqlite:///./import_control_dev.db"
    enable_legacy_api: bool = False
    reviewed_rule_pack_path: Path | None = None
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    storage_dir: Path = Path("./storage")
    cors_origins: list[str] = ["http://localhost:3000"]
    data_class: str = "synthetic"  # CON-007 / DR-014: synthetic data only in this scope


settings = Settings()
