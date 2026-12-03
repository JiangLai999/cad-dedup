# -*- coding: utf-8 -*-
"""Application settings loaded from environment / .env (pydantic-settings)."""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # application
    app_name: str = "CAD Dedup Platform"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    # security
    secret_key: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_access_minutes: int = 30
    jwt_refresh_days: int = 7
    seed_admin: bool = True
    admin_username: str = "admin"
    admin_password: str = "change-me-admin"
    admin_email: str = "admin@example.com"

    # database / queue
    database_url: str = "sqlite:///./cad_dedup.db"
    redis_url: str = "redis://localhost:6379/0"

    # storage
    storage_backend: str = "local"  # local | minio
    storage_local_root: str = "./data/storage"
    s3_endpoint: str = "minio:9000"
    s3_bucket: str = "cad-dedup"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_secure: bool = False

    # uploads / processing
    max_upload_mb: int = 200
    supported_formats: str = "dxf"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def supported_format_list(self) -> list[str]:
        return [fmt.strip().lower() for fmt in self.supported_formats.split(",") if fmt.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
