"""Centralized configuration via pydantic-settings."""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # API
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    API_ADMIN_USERNAME: str = "admin"
    API_ADMIN_PASSWORD: str = "admin"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Pinata / IPFS
    PINATA_JWT: str = ""
    PINATA_GATEWAY: str = "https://gateway.pinata.cloud"

    # Blockchain
    RPC_URL: str = "https://rpc-amoy.polygon.technology"
    CHAIN_ID: int = 80002
    PRIVATE_KEY: str = ""
    CONTRACT_ADDRESS: str = ""

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Sentry
    SENTRY_DSN: str = ""

    # General
    LOG_LEVEL: str = "INFO"
    MAX_IMAGE_SIZE_MB: int = 20
    ALLOWED_EXTENSIONS: str = "png,jpg,jpeg,bmp,tiff"

    @property
    def allowed_ext_list(self) -> list[str]:
        return [e.strip().lower() for e in self.ALLOWED_EXTENSIONS.split(",")]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
