"""Application settings, loaded from environment variables and/or a .env file."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    secret_key: str = "dev-insecure-change-me"
    database_url: str = "sqlite:///./data/sortai.db"
    seed_on_start: bool = True
    allow_registration: bool = True
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 8
    default_language: str = "en"
    prediction_provider: str = "mock"
    token_exp_hours: int = 24 * 7

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
