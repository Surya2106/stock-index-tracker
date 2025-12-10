"""
Application Configuration Module

This module uses Pydantic Settings for type-safe configuration management.
Follows the Single Responsibility Principle - handles only configuration concerns.
"""
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    Attributes:
        app_name: Name of the application
        app_version: Current version of the application
        debug: Enable debug mode
        environment: Current environment (development, staging, production)

        # Database Settings
        database_path: Path to DuckDB database file

        # Redis Settings
        redis_host: Redis server hostname
        redis_port: Redis server port
        redis_db: Redis database number
        redis_password: Optional Redis password
        redis_cache_ttl: Cache TTL in seconds (default: 1 hour)

        # Data Provider Settings
        data_provider: Primary data provider to use
        polygon_api_key: API key for Polygon.io (optional)
        alpha_vantage_api_key: API key for Alpha Vantage (optional)

        # Index Configuration
        index_size: Number of stocks in the index (default: 100)
        min_history_days: Minimum trading days of history required

        # Export Settings
        export_dir: Directory for exported files
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Application Settings
    app_name: str = "Stock Index Tracker"
    app_version: str = "1.0.0"
    debug: bool = Field(default=False, description="Enable debug mode")
    environment: Literal["development", "staging", "production"] = "development"

    # API Settings
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Database Settings
    database_path: str = Field(
        default="./data/stock_index.duckdb",
        description="Path to DuckDB database file"
    )

    # Redis Settings
    redis_host: str = Field(default="localhost", description="Redis server hostname")
    redis_port: int = Field(default=6379, description="Redis server port")
    redis_db: int = Field(default=0, description="Redis database number")
    redis_password: Optional[str] = Field(default=None, description="Redis password")
    redis_cache_ttl: int = Field(
        default=3600,
        description="Cache TTL in seconds (default: 1 hour)"
    )

    # Data Provider Settings
    data_provider: Literal["yahoo", "polygon"] = Field(
        default="yahoo",
        description="Primary data provider (yahoo or polygon)"
    )
    polygon_api_key: Optional[str] = Field(
        default=None,
        description="Polygon.io API key"
    )
    alpha_vantage_api_key: Optional[str] = Field(
        default=None,
        description="Alpha Vantage API key"
    )

    # Index Configuration
    index_size: int = Field(
        default=100,
        ge=1,
        le=500,
        description="Number of stocks in the index"
    )
    min_history_days: int = Field(
        default=30,
        ge=1,
        description="Minimum trading days of history required"
    )

    # Export Settings
    export_dir: str = Field(
        default="./exports",
        description="Directory for exported Excel files"
    )

    @field_validator("database_path", "export_dir")
    @classmethod
    def create_directories(cls, v: str) -> str:
        """Ensure directories exist for file paths."""
        path = Path(v)
        if path.suffix:  # It's a file path
            path.parent.mkdir(parents=True, exist_ok=True)
        else:  # It's a directory
            path.mkdir(parents=True, exist_ok=True)
        return v

    @property
    def redis_url(self) -> str:
        """Construct Redis connection URL."""
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """
    Get cached settings instance.

    Uses LRU cache to avoid re-reading environment variables
    on every settings access.

    Returns:
        Settings: Application settings instance
    """
    return Settings()


# Convenience function for dependency injection
def get_settings_dependency() -> Settings:
    """Dependency injection function for FastAPI."""
    return get_settings()