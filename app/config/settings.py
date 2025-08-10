"""
Application Configuration
Pydantic-based settings management
"""

from pydantic import Field
from pydantic_settings import BaseSettings
from typing import Optional
import os

class DatabaseSettings(BaseSettings):
    """Database configuration"""
    postgres_user: str = Field(default="longorshort", env="POSTGRES_USER")
    postgres_password: str = Field(default="trading123", env="POSTGRES_PASSWORD")
    postgres_host: str = Field(default="localhost", env="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, env="POSTGRES_PORT")
    postgres_db: str = Field(default="longorshort_db", env="POSTGRES_DB")
    
    redis_host: str = Field(default="localhost", env="REDIS_HOST")
    redis_port: int = Field(default=6379, env="REDIS_PORT")
    redis_db: int = Field(default=0, env="REDIS_DB")
    redis_password: Optional[str] = Field(default=None, env="REDIS_PASSWORD")
    
    model_config = {"extra": "ignore"}
    
    @property
    def postgres_url(self) -> str:
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
    
    @property
    def redis_url(self) -> str:
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

class TradingSettings(BaseSettings):
    """Trading configuration"""
    # Risk Management
    max_position_size: float = Field(default=0.1, description="Maximum position size as fraction of portfolio")
    max_daily_loss: float = Field(default=0.05, description="Maximum daily loss as fraction of portfolio")
    stop_loss_percentage: float = Field(default=0.02, description="Default stop loss percentage")
    take_profit_percentage: float = Field(default=0.05, description="Default take profit percentage")
    
    # Model Parameters
    model_confidence_threshold: float = Field(default=0.6, description="Minimum confidence for trade execution")
    feature_update_interval: int = Field(default=60, description="Feature update interval in seconds")
    model_retraining_hours: int = Field(default=24, description="Model retraining interval in hours")
    
    # Trading Parameters
    transaction_cost: float = Field(default=0.001, description="Transaction cost as fraction")
    max_concurrent_trades: int = Field(default=5, description="Maximum concurrent trades")
    trade_timeout_minutes: int = Field(default=1440, description="Trade timeout in minutes (24h)")
    
    model_config = {"extra": "ignore"}

class ExchangeSettings(BaseSettings):
    """Exchange API configuration"""
    binance_api_key: Optional[str] = Field(default=None, env="BINANCE_API_KEY")
    binance_secret_key: Optional[str] = Field(default=None, env="BINANCE_SECRET_KEY")
    binance_testnet: bool = Field(default=True, env="BINANCE_TESTNET")
    
    coinbase_api_key: Optional[str] = Field(default=None, env="COINBASE_API_KEY")
    coinbase_secret_key: Optional[str] = Field(default=None, env="COINBASE_SECRET_KEY")
    coinbase_passphrase: Optional[str] = Field(default=None, env="COINBASE_PASSPHRASE")
    coinbase_sandbox: bool = Field(default=True, env="COINBASE_SANDBOX")
    
    model_config = {"extra": "ignore"}

class SecuritySettings(BaseSettings):
    """Security configuration"""
    secret_key: str = Field(default="your-secret-key-here", env="SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")
    jwt_expiration_hours: int = Field(default=24, env="JWT_EXPIRATION_HOURS")
    
    # API Rate Limiting
    rate_limit_requests: int = Field(default=100, description="Requests per minute per IP")
    rate_limit_window: int = Field(default=60, description="Rate limit window in seconds")
    
    model_config = {"extra": "ignore"}

class Settings(BaseSettings):
    """Main application settings"""
    # Application
    app_name: str = "LongOrShort Trading API"
    app_version: str = "1.0.0"
    debug: bool = Field(default=False, env="DEBUG")
    
    # Server
    host: str = Field(default="0.0.0.0", env="HOST")
    port: int = Field(default=8000, env="PORT")
    
    # Logging
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_file: Optional[str] = Field(default=None, env="LOG_FILE")
    
    # Environment
    environment: str = Field(default="development", env="ENVIRONMENT")
    
    # Sub-settings
    database: DatabaseSettings = DatabaseSettings()
    trading: TradingSettings = TradingSettings()
    exchange: ExchangeSettings = ExchangeSettings()
    security: SecuritySettings = SecuritySettings()
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "ignore"
    }

# Global settings instance
_settings = None

def get_settings() -> Settings:
    """Get application settings (singleton)"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
