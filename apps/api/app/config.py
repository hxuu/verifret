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
    # Server-side only. Enables admin invitations, account deletion and bans.
    supabase_service_role_key: str = ""
    # Public web origin used in invitation and password links. Defaults to the first CORS origin.
    web_origin: str = ""
    storage_dir: Path = Path("./storage")
    cors_origins: list[str] = ["http://localhost:3000"]
    data_class: str = "synthetic"  # CON-007 / DR-014: synthetic data only in this scope

    # Public-surface guardrails. Off by default so local tests stay unchanged.
    enable_docs: bool = False
    max_api_body_bytes: int = 64 * 1024
    api_requests_per_minute: int = 300
    reviewer_writes_per_minute: int = 60
    uploads_per_minute: int = 12

    # Grounded field suggestions. "off" | "stub" | "codex" | "auto".
    llm_backend: str = "off"
    llm_model: str = "gpt-6.2-sol"
    llm_reasoning_effort: str = "low"
    llm_codex_bin: str = "codex"
    llm_timeout_seconds: int = 120
    llm_calls_per_minute: int = 6
    llm_cache_dir: Path = Path("./storage/llm-cache")
    # When the API runs as root, drop the model subprocess to this account so
    # untrusted document text cannot read the service environment.
    llm_run_as: str = ""
    llm_home: str = ""
    # Workspace provider credentials are encrypted with this key. When empty a
    # key file is created under the storage directory.
    extraction_key: str = ""
    # Only enable for local development: allow plain HTTP / private provider URLs.
    llm_allow_private_http: bool = False
    ocr_enabled: bool = False


settings = Settings()
