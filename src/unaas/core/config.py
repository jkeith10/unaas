"""
Configuration management for UNAAS.

This module provides comprehensive configuration management with environment-specific
settings, validation, and secure handling of sensitive data.
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseSettings, Field, validator
from pydantic_settings import SettingsConfigDict
import yaml


class DatabaseSettings(BaseSettings):
    """Database configuration settings."""
    
    url: str = Field(
        default="sqlite:///./unaas.db",
        description="Database URL"
    )
    echo: bool = Field(
        default=False,
        description="Enable SQL query logging"
    )
    pool_size: int = Field(
        default=10,
        description="Database connection pool size"
    )
    max_overflow: int = Field(
        default=20,
        description="Maximum overflow connections"
    )
    pool_timeout: int = Field(
        default=30,
        description="Pool timeout in seconds"
    )
    pool_recycle: int = Field(
        default=3600,
        description="Pool recycle time in seconds"
    )


class RedisSettings(BaseSettings):
    """Redis configuration settings."""
    
    url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis URL"
    )
    max_connections: int = Field(
        default=100,
        description="Maximum Redis connections"
    )
    socket_timeout: int = Field(
        default=30,
        description="Socket timeout in seconds"
    )
    socket_connect_timeout: int = Field(
        default=30,
        description="Socket connect timeout in seconds"
    )
    retry_on_timeout: bool = Field(
        default=True,
        description="Retry on timeout"
    )


class AISettings(BaseSettings):
    """AI service configuration settings."""
    
    openai_api_key: str = Field(
        default="",
        description="OpenAI API key"
    )
    openai_api_base: str = Field(
        default="https://api.openai.com/v1",
        description="OpenAI API base URL"
    )
    anthropic_api_key: str = Field(
        default="",
        description="Anthropic API key"
    )
    default_model: str = Field(
        default="gpt-4-turbo-preview",
        description="Default AI model"
    )
    max_tokens: int = Field(
        default=4096,
        description="Maximum tokens per request"
    )
    temperature: float = Field(
        default=0.7,
        description="AI model temperature"
    )
    timeout: int = Field(
        default=60,
        description="AI API timeout in seconds"
    )
    max_retries: int = Field(
        default=3,
        description="Maximum API retries"
    )


class AgentSettings(BaseSettings):
    """Agent configuration settings."""
    
    max_workers: int = Field(
        default=10,
        description="Maximum number of worker agents"
    )
    task_timeout: int = Field(
        default=300,
        description="Task timeout in seconds"
    )
    heartbeat_interval: int = Field(
        default=30,
        description="Agent heartbeat interval in seconds"
    )
    max_retries: int = Field(
        default=3,
        description="Maximum task retries"
    )
    retry_delay: int = Field(
        default=5,
        description="Retry delay in seconds"
    )
    memory_cleanup_interval: int = Field(
        default=3600,
        description="Memory cleanup interval in seconds"
    )


class MemorySettings(BaseSettings):
    """Memory system configuration settings."""
    
    episodic_retention_days: int = Field(
        default=90,
        description="Episodic memory retention in days"
    )
    procedural_max_skills: int = Field(
        default=1000,
        description="Maximum number of procedural skills"
    )
    semantic_max_facts: int = Field(
        default=10000,
        description="Maximum number of semantic facts"
    )
    embedding_model: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        description="Embedding model for semantic search"
    )
    similarity_threshold: float = Field(
        default=0.7,
        description="Similarity threshold for memory retrieval"
    )
    compression_enabled: bool = Field(
        default=True,
        description="Enable memory compression"
    )


class SecuritySettings(BaseSettings):
    """Security configuration settings."""
    
    secret_key: str = Field(
        default="your-secret-key-change-this",
        description="Secret key for encryption"
    )
    algorithm: str = Field(
        default="HS256",
        description="JWT algorithm"
    )
    access_token_expire_minutes: int = Field(
        default=30,
        description="Access token expiration in minutes"
    )
    encryption_key: Optional[str] = Field(
        default=None,
        description="Encryption key for sensitive data"
    )
    allowed_hosts: List[str] = Field(
        default=["*"],
        description="Allowed hosts for CORS"
    )
    enable_https: bool = Field(
        default=False,
        description="Enable HTTPS enforcement"
    )


class MonitoringSettings(BaseSettings):
    """Monitoring and logging configuration settings."""
    
    log_level: str = Field(
        default="INFO",
        description="Logging level"
    )
    log_format: str = Field(
        default="json",
        description="Log format (json or text)"
    )
    enable_metrics: bool = Field(
        default=True,
        description="Enable Prometheus metrics"
    )
    metrics_port: int = Field(
        default=8001,
        description="Metrics server port"
    )
    enable_tracing: bool = Field(
        default=False,
        description="Enable distributed tracing"
    )
    sentry_dsn: Optional[str] = Field(
        default=None,
        description="Sentry DSN for error tracking"
    )
    elastic_apm_url: Optional[str] = Field(
        default=None,
        description="Elastic APM server URL"
    )


class APISettings(BaseSettings):
    """API server configuration settings."""
    
    host: str = Field(
        default="0.0.0.0",
        description="API server host"
    )
    port: int = Field(
        default=8000,
        description="API server port"
    )
    workers: int = Field(
        default=1,
        description="Number of worker processes"
    )
    reload: bool = Field(
        default=False,
        description="Enable auto-reload in development"
    )
    access_log: bool = Field(
        default=True,
        description="Enable access logging"
    )
    enable_cors: bool = Field(
        default=True,
        description="Enable CORS"
    )
    cors_origins: List[str] = Field(
        default=["*"],
        description="Allowed CORS origins"
    )


class Settings(BaseSettings):
    """Main application settings."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_nested_delimiter="__"
    )
    
    # Environment
    environment: str = Field(
        default="development",
        description="Application environment"
    )
    debug: bool = Field(
        default=False,
        description="Enable debug mode"
    )
    
    # Application
    app_name: str = Field(
        default="UNAAS",
        description="Application name"
    )
    app_version: str = Field(
        default="1.0.0",
        description="Application version"
    )
    
    # Data directories
    data_dir: Path = Field(
        default=Path("./data"),
        description="Data directory path"
    )
    logs_dir: Path = Field(
        default=Path("./data/logs"),
        description="Logs directory path"
    )
    cache_dir: Path = Field(
        default=Path("./data/cache"),
        description="Cache directory path"
    )
    memory_dir: Path = Field(
        default=Path("./data/memory"),
        description="Memory directory path"
    )
    
    # Component settings
    database: DatabaseSettings = Field(
        default_factory=DatabaseSettings,
        description="Database settings"
    )
    redis: RedisSettings = Field(
        default_factory=RedisSettings,
        description="Redis settings"
    )
    ai: AISettings = Field(
        default_factory=AISettings,
        description="AI service settings"
    )
    agents: AgentSettings = Field(
        default_factory=AgentSettings,
        description="Agent settings"
    )
    memory: MemorySettings = Field(
        default_factory=MemorySettings,
        description="Memory settings"
    )
    security: SecuritySettings = Field(
        default_factory=SecuritySettings,
        description="Security settings"
    )
    monitoring: MonitoringSettings = Field(
        default_factory=MonitoringSettings,
        description="Monitoring settings"
    )
    api: APISettings = Field(
        default_factory=APISettings,
        description="API settings"
    )
    
    @validator("data_dir", "logs_dir", "cache_dir", "memory_dir")
    def create_directories(cls, v: Path) -> Path:
        """Create directories if they don't exist."""
        v.mkdir(parents=True, exist_ok=True)
        return v
    
    @validator("environment")
    def validate_environment(cls, v: str) -> str:
        """Validate environment value."""
        allowed = ["development", "testing", "staging", "production"]
        if v not in allowed:
            raise ValueError(f"Environment must be one of: {allowed}")
        return v
    
    @classmethod
    def from_yaml(cls, config_path: Union[str, Path]) -> "Settings":
        """Load settings from YAML file."""
        config_path = Path(config_path)
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")
        
        with open(config_path, "r", encoding="utf-8") as f:
            config_data = yaml.safe_load(f)
        
        return cls(**config_data)
    
    def to_yaml(self, output_path: Union[str, Path]) -> None:
        """Save settings to YAML file."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(self.dict(), f, default_flow_style=False, indent=2)
    
    def get_database_url(self) -> str:
        """Get database URL with environment variable substitution."""
        return self.database.url
    
    def get_redis_url(self) -> str:
        """Get Redis URL with environment variable substitution."""
        return self.redis.url
    
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == "production"
    
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.environment == "development"
    
    def get_log_config(self) -> Dict[str, Any]:
        """Get logging configuration."""
        return {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "json": {
                    "()": "structlog.stdlib.ProcessorFormatter",
                    "processor": "structlog.dev.ConsoleRenderer",
                },
                "text": {
                    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                },
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": self.monitoring.log_format,
                    "level": self.monitoring.log_level,
                },
                "file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "filename": self.logs_dir / "unaas.log",
                    "maxBytes": 10485760,  # 10MB
                    "backupCount": 5,
                    "formatter": self.monitoring.log_format,
                    "level": self.monitoring.log_level,
                },
            },
            "loggers": {
                "unaas": {
                    "handlers": ["console", "file"],
                    "level": self.monitoring.log_level,
                    "propagate": False,
                },
                "root": {
                    "handlers": ["console"],
                    "level": "WARNING",
                },
            },
        }


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get global settings instance."""
    return settings


def reload_settings() -> Settings:
    """Reload settings from environment."""
    global settings
    settings = Settings()
    return settings

