#!/usr/bin/env python3
"""
Advanced Configuration Manager
Environment-based, dynamic, and versioned configuration management
"""

import os
import json
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum
import logging
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings

logger = logging.getLogger("longorshort.config")

class Environment(str, Enum):
    """Supported environments"""
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TESTING = "testing"

class ConfigSource(str, Enum):
    """Configuration sources"""
    ENV_FILE = "env_file"
    ENVIRONMENT_VARS = "environment_vars"
    CONFIG_FILE = "config_file"
    DATABASE = "database"
    REMOTE_API = "remote_api"

class ConfigMetadata(BaseModel):
    """Configuration metadata"""
    version: str
    last_updated: datetime
    source: ConfigSource
    environment: Environment
    checksum: Optional[str] = None

class TradingConfigProfile(BaseModel):
    """Trading configuration profile"""
    name: str
    description: str
    risk_level: str  # "conservative", "moderate", "aggressive"
    max_position_size: float
    max_daily_loss: float
    stop_loss_percentage: float
    take_profit_percentage: float
    model_confidence_threshold: float
    transaction_cost: float
    max_concurrent_trades: int

class ModelConfigProfile(BaseModel):
    """ML Model configuration profile"""
    name: str
    model_type: str  # "xgboost", "lstm", "ensemble"
    model_path: str
    scaler_path: Optional[str] = None
    feature_selector_path: Optional[str] = None
    confidence_threshold: float
    retrain_interval_hours: int
    feature_update_interval: int

class DynamicConfig(BaseSettings):
    """Dynamic configuration that can be updated at runtime"""
    
    # Environment
    environment: Environment = Field(default=Environment.DEVELOPMENT, env="ENVIRONMENT")
    debug_mode: bool = Field(default=True, env="DEBUG_MODE")
    
    # Trading Profiles
    active_trading_profile: str = Field(default="moderate", env="ACTIVE_TRADING_PROFILE")
    active_model_profile: str = Field(default="xgboost_default", env="ACTIVE_MODEL_PROFILE")
    
    # Feature Flags
    enable_real_trading: bool = Field(default=False, env="ENABLE_REAL_TRADING")
    enable_paper_trading: bool = Field(default=True, env="ENABLE_PAPER_TRADING")
    enable_ml_predictions: bool = Field(default=True, env="ENABLE_ML_PREDICTIONS")
    enable_websocket_streaming: bool = Field(default=True, env="ENABLE_WEBSOCKET_STREAMING")
    enable_email_alerts: bool = Field(default=False, env="ENABLE_EMAIL_ALERTS")
    enable_telegram_alerts: bool = Field(default=False, env="ENABLE_TELEGRAM_ALERTS")
    
    # Performance Settings
    max_api_requests_per_minute: int = Field(default=100, env="MAX_API_REQUESTS_PER_MINUTE")
    cache_ttl_seconds: int = Field(default=300, env="CACHE_TTL_SECONDS")
    websocket_heartbeat_interval: int = Field(default=30, env="WEBSOCKET_HEARTBEAT_INTERVAL")
    
    # Monitoring
    enable_metrics_collection: bool = Field(default=True, env="ENABLE_METRICS_COLLECTION")
    metrics_retention_days: int = Field(default=30, env="METRICS_RETENTION_DAYS")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    
    model_config = {"extra": "ignore"}

class ConfigurationManager:
    """Advanced configuration management system"""
    
    def __init__(self, config_dir: str = "config", environment: Optional[Environment] = None):
        self.config_dir = Path(config_dir)
        self.environment = environment or Environment(os.getenv("ENVIRONMENT", "development"))
        self.config_cache: Dict[str, Any] = {}
        self.trading_profiles: Dict[str, TradingConfigProfile] = {}
        self.model_profiles: Dict[str, ModelConfigProfile] = {}
        self.dynamic_config: Optional[DynamicConfig] = None
        self.metadata: Optional[ConfigMetadata] = None
        
        # Create config directory if not exists
        self.config_dir.mkdir(exist_ok=True)
        
        # Initialize configurations
        self._load_default_profiles()
        self._load_dynamic_config()
    
    def _load_default_profiles(self):
        """Load default configuration profiles"""
        
        # Default Trading Profiles
        self.trading_profiles = {
            "conservative": TradingConfigProfile(
                name="conservative",
                description="Low risk, steady returns",
                risk_level="conservative",
                max_position_size=0.05,
                max_daily_loss=0.02,
                stop_loss_percentage=0.015,
                take_profit_percentage=0.03,
                model_confidence_threshold=0.8,
                transaction_cost=0.001,
                max_concurrent_trades=3
            ),
            "moderate": TradingConfigProfile(
                name="moderate",
                description="Balanced risk-reward",
                risk_level="moderate",
                max_position_size=0.1,
                max_daily_loss=0.05,
                stop_loss_percentage=0.02,
                take_profit_percentage=0.05,
                model_confidence_threshold=0.65,
                transaction_cost=0.001,
                max_concurrent_trades=5
            ),
            "aggressive": TradingConfigProfile(
                name="aggressive",
                description="High risk, high reward",
                risk_level="aggressive",
                max_position_size=0.2,
                max_daily_loss=0.1,
                stop_loss_percentage=0.03,
                take_profit_percentage=0.08,
                model_confidence_threshold=0.55,
                transaction_cost=0.001,
                max_concurrent_trades=8
            )
        }
        
        # Default Model Profiles
        self.model_profiles = {
            "xgboost_default": ModelConfigProfile(
                name="xgboost_default",
                model_type="xgboost",
                model_path="models/advanced_xgb_model.joblib",
                scaler_path="models/advanced_scaler.joblib",
                feature_selector_path="models/feature_selector.joblib",
                confidence_threshold=0.65,
                retrain_interval_hours=24,
                feature_update_interval=60
            ),
            "xgboost_conservative": ModelConfigProfile(
                name="xgboost_conservative",
                model_type="xgboost",
                model_path="models/advanced_xgb_model.joblib",
                scaler_path="models/advanced_scaler.joblib",
                feature_selector_path="models/feature_selector.joblib",
                confidence_threshold=0.8,
                retrain_interval_hours=12,
                feature_update_interval=30
            )
        }
    
    def _load_dynamic_config(self):
        """Load dynamic configuration"""
        try:
            self.dynamic_config = DynamicConfig()
            logger.info(f"✅ Dynamic config loaded for environment: {self.dynamic_config.environment}")
        except Exception as e:
            logger.error(f"❌ Failed to load dynamic config: {e}")
            self.dynamic_config = DynamicConfig()
    
    def get_config(self, key: str, default: Any = None) -> Any:
        """Get configuration value"""
        if self.dynamic_config and hasattr(self.dynamic_config, key):
            return getattr(self.dynamic_config, key)
        return self.config_cache.get(key, default)
    
    def set_config(self, key: str, value: Any, persist: bool = False) -> bool:
        """Set configuration value"""
        try:
            if self.dynamic_config and hasattr(self.dynamic_config, key):
                setattr(self.dynamic_config, key, value)
            
            self.config_cache[key] = value
            
            if persist:
                self._persist_config()
            
            logger.info(f"✅ Config updated: {key} = {value}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to set config {key}: {e}")
            return False
    
    def get_trading_profile(self, profile_name: Optional[str] = None) -> TradingConfigProfile:
        """Get active trading profile"""
        if profile_name is None:
            profile_name = self.dynamic_config.active_trading_profile
        
        if profile_name in self.trading_profiles:
            return self.trading_profiles[profile_name]
        else:
            logger.warning(f"⚠️ Trading profile '{profile_name}' not found, using 'moderate'")
            return self.trading_profiles["moderate"]
    
    def get_model_profile(self, profile_name: Optional[str] = None) -> ModelConfigProfile:
        """Get active model profile"""
        if profile_name is None:
            profile_name = self.dynamic_config.active_model_profile
        
        if profile_name in self.model_profiles:
            return self.model_profiles[profile_name]
        else:
            logger.warning(f"⚠️ Model profile '{profile_name}' not found, using 'xgboost_default'")
            return self.model_profiles["xgboost_default"]
    
    def add_trading_profile(self, profile: TradingConfigProfile) -> bool:
        """Add new trading profile"""
        try:
            self.trading_profiles[profile.name] = profile
            logger.info(f"✅ Added trading profile: {profile.name}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to add trading profile: {e}")
            return False
    
    def add_model_profile(self, profile: ModelConfigProfile) -> bool:
        """Add new model profile"""
        try:
            self.model_profiles[profile.name] = profile
            logger.info(f"✅ Added model profile: {profile.name}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to add model profile: {e}")
            return False
    
    def switch_trading_profile(self, profile_name: str) -> bool:
        """Switch active trading profile"""
        if profile_name in self.trading_profiles:
            self.dynamic_config.active_trading_profile = profile_name
            logger.info(f"✅ Switched to trading profile: {profile_name}")
            return True
        else:
            logger.error(f"❌ Trading profile '{profile_name}' not found")
            return False
    
    def switch_model_profile(self, profile_name: str) -> bool:
        """Switch active model profile"""
        if profile_name in self.model_profiles:
            self.dynamic_config.active_model_profile = profile_name
            logger.info(f"✅ Switched to model profile: {profile_name}")
            return True
        else:
            logger.error(f"❌ Model profile '{profile_name}' not found")
            return False
    
    def enable_feature(self, feature_name: str) -> bool:
        """Enable a feature flag"""
        return self.set_config(f"enable_{feature_name}", True, persist=True)
    
    def disable_feature(self, feature_name: str) -> bool:
        """Disable a feature flag"""
        return self.set_config(f"enable_{feature_name}", False, persist=True)
    
    def is_feature_enabled(self, feature_name: str) -> bool:
        """Check if feature is enabled"""
        return self.get_config(f"enable_{feature_name}", False)
    
    def export_config(self, format: str = "json") -> str:
        """Export configuration to string"""
        config_data = {
            "metadata": {
                "version": "1.0.0",
                "environment": self.environment.value,
                "exported_at": datetime.now().isoformat()
            },
            "dynamic_config": self.dynamic_config.model_dump() if self.dynamic_config else {},
            "trading_profiles": {name: profile.model_dump() for name, profile in self.trading_profiles.items()},
            "model_profiles": {name: profile.model_dump() for name, profile in self.model_profiles.items()}
        }
        
        if format.lower() == "json":
            return json.dumps(config_data, indent=2)
        elif format.lower() == "yaml":
            return yaml.dump(config_data, default_flow_style=False)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    def import_config(self, config_str: str, format: str = "json") -> bool:
        """Import configuration from string"""
        try:
            if format.lower() == "json":
                config_data = json.loads(config_str)
            elif format.lower() == "yaml":
                config_data = yaml.safe_load(config_str)
            else:
                raise ValueError(f"Unsupported format: {format}")
            
            # Import trading profiles
            if "trading_profiles" in config_data:
                for name, profile_data in config_data["trading_profiles"].items():
                    profile = TradingConfigProfile(**profile_data)
                    self.trading_profiles[name] = profile
            
            # Import model profiles
            if "model_profiles" in config_data:
                for name, profile_data in config_data["model_profiles"].items():
                    profile = ModelConfigProfile(**profile_data)
                    self.model_profiles[name] = profile
            
            logger.info(f"✅ Configuration imported successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to import configuration: {e}")
            return False
    
    def _persist_config(self):
        """Persist configuration to file"""
        try:
            config_file = self.config_dir / f"config_{self.environment.value}.json"
            config_data = self.export_config("json")
            
            with open(config_file, 'w') as f:
                f.write(config_data)
            
            logger.info(f"✅ Configuration persisted to {config_file}")
        except Exception as e:
            logger.error(f"❌ Failed to persist configuration: {e}")
    
    def get_config_summary(self) -> Dict[str, Any]:
        """Get configuration summary"""
        return {
            "environment": self.environment.value,
            "active_trading_profile": self.dynamic_config.active_trading_profile,
            "active_model_profile": self.dynamic_config.active_model_profile,
            "feature_flags": {
                "real_trading": self.dynamic_config.enable_real_trading,
                "paper_trading": self.dynamic_config.enable_paper_trading,
                "ml_predictions": self.dynamic_config.enable_ml_predictions,
                "websocket_streaming": self.dynamic_config.enable_websocket_streaming,
                "email_alerts": self.dynamic_config.enable_email_alerts,
                "telegram_alerts": self.dynamic_config.enable_telegram_alerts
            },
            "available_trading_profiles": list(self.trading_profiles.keys()),
            "available_model_profiles": list(self.model_profiles.keys()),
            "performance_settings": {
                "max_api_requests_per_minute": self.dynamic_config.max_api_requests_per_minute,
                "cache_ttl_seconds": self.dynamic_config.cache_ttl_seconds,
                "websocket_heartbeat_interval": self.dynamic_config.websocket_heartbeat_interval
            }
        }

# Global configuration manager instance
_config_manager: Optional[ConfigurationManager] = None

def get_config_manager() -> ConfigurationManager:
    """Get global configuration manager instance"""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigurationManager()
    return _config_manager

def get_trading_config() -> TradingConfigProfile:
    """Get current trading configuration"""
    return get_config_manager().get_trading_profile()

def get_model_config() -> ModelConfigProfile:
    """Get current model configuration"""
    return get_config_manager().get_model_profile()

def is_feature_enabled(feature_name: str) -> bool:
    """Check if a feature is enabled"""
    return get_config_manager().is_feature_enabled(feature_name)
