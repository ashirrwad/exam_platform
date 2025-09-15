from pydantic import Field
from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    """Application configuration with environment variable support"""
    
    # Database Configuration
    mongodb_url: str = Field(default="mongodb://localhost:27017", env="MONGODB_URL")
    database_name: str = Field(default="exam_platform", env="DATABASE_NAME")
    
    # Security Configuration
    secret_key: str = Field(default="your-secret-key-change-in-production", env="SECRET_KEY")
    algorithm: str = Field(default="HS256", env="ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, env="ACCESS_TOKEN_EXPIRE_MINUTES")
    
    # Redis Configuration
    redis_url: str = Field(default="redis://localhost:6379", env="REDIS_URL")
    
    # Application Configuration
    environment: str = Field(default="development", env="ENVIRONMENT")
    debug: bool = Field(default=True, env="DEBUG")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    
    # Rate Limiting Configuration
    rate_limit_submissions: str = Field(default="10/minute", env="RATE_LIMIT_SUBMISSIONS")
    rate_limit_results: str = Field(default="5/minute", env="RATE_LIMIT_RESULTS")
    rate_limit_predictions: str = Field(default="5/minute", env="RATE_LIMIT_PREDICTIONS")
    
    # Performance Configuration
    max_connection_pool_size: int = Field(default=100, env="MAX_CONNECTION_POOL_SIZE")
    connection_timeout_seconds: int = Field(default=30, env="CONNECTION_TIMEOUT_SECONDS")
    
    # Business Logic Configuration
    max_predictions_per_user: int = Field(default=50, env="MAX_PREDICTIONS_PER_USER")
    default_confidence_threshold: float = Field(default=0.7, env="DEFAULT_CONFIDENCE_THRESHOLD")
    
    class Config:
        env_file = ".env"
        case_sensitive = False

# Global settings instance
settings = Settings()

# Environment-specific configurations
def get_database_url() -> str:
    """Get database URL with environment-specific modifications"""
    if settings.environment == "test":
        return f"{settings.mongodb_url}_test"
    return settings.mongodb_url

def is_production() -> bool:
    """Check if running in production environment"""
    return settings.environment.lower() == "production"

def is_development() -> bool:
    """Check if running in development environment"""
    return settings.environment.lower() == "development"