#!/usr/bin/env python3
"""
Dynamic Configuration Service
Real-time configuration management with validation and change notifications
"""

import asyncio
import json
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
import logging
from pydantic import ValidationError

from app.config.config_manager import (
    get_config_manager,
    ConfigurationManager,
    TradingConfigProfile,
    ModelConfigProfile
)

logger = logging.getLogger("longorshort.config.service")

class ConfigChangeEvent:
    """Configuration change event"""
    
    def __init__(self, key: str, old_value: Any, new_value: Any, timestamp: datetime = None):
        self.key = key
        self.old_value = old_value
        self.new_value = new_value
        self.timestamp = timestamp or datetime.now()
        self.change_id = f"{key}_{int(self.timestamp.timestamp())}"

class ConfigValidationRule:
    """Configuration validation rule"""
    
    def __init__(self, key: str, validator: Callable[[Any], bool], error_message: str):
        self.key = key
        self.validator = validator
        self.error_message = error_message

class DynamicConfigService:
    """Dynamic configuration service with real-time updates"""
    
    def __init__(self):
        self.config_manager = get_config_manager()
        self.change_listeners: List[Callable[[ConfigChangeEvent], None]] = []
        self.validation_rules: Dict[str, List[ConfigValidationRule]] = {}
        self.change_history: List[ConfigChangeEvent] = []
        self.max_history_size = 1000
        
        # Setup default validation rules
        self._setup_default_validation_rules()
    
    def _setup_default_validation_rules(self):
        """Setup default validation rules"""
        
        # Trading configuration validation
        self.add_validation_rule(
            "max_position_size",
            lambda x: 0 < x <= 1.0,
            "Position size must be between 0 and 1.0 (0-100%)"
        )
        
        self.add_validation_rule(
            "max_daily_loss",
            lambda x: 0 < x <= 0.5,
            "Daily loss limit must be between 0 and 0.5 (0-50%)"
        )
        
        self.add_validation_rule(
            "model_confidence_threshold",
            lambda x: 0.5 <= x <= 1.0,
            "Model confidence threshold must be between 0.5 and 1.0"
        )
        
        self.add_validation_rule(
            "max_concurrent_trades",
            lambda x: isinstance(x, int) and 1 <= x <= 20,
            "Max concurrent trades must be an integer between 1 and 20"
        )
        
        # Performance validation
        self.add_validation_rule(
            "max_api_requests_per_minute",
            lambda x: isinstance(x, int) and 1 <= x <= 10000,
            "API rate limit must be between 1 and 10000 requests per minute"
        )
        
        self.add_validation_rule(
            "cache_ttl_seconds",
            lambda x: isinstance(x, int) and 1 <= x <= 3600,
            "Cache TTL must be between 1 and 3600 seconds"
        )
    
    def add_validation_rule(self, key: str, validator: Callable[[Any], bool], error_message: str):
        """Add validation rule for configuration key"""
        if key not in self.validation_rules:
            self.validation_rules[key] = []
        
        rule = ConfigValidationRule(key, validator, error_message)
        self.validation_rules[key].append(rule)
        logger.info(f"✅ Added validation rule for {key}")
    
    def validate_config_change(self, key: str, value: Any) -> Dict[str, Any]:
        """Validate configuration change"""
        validation_result = {
            "is_valid": True,
            "errors": [],
            "warnings": []
        }
        
        # Check validation rules
        if key in self.validation_rules:
            for rule in self.validation_rules[key]:
                try:
                    if not rule.validator(value):
                        validation_result["is_valid"] = False
                        validation_result["errors"].append(rule.error_message)
                except Exception as e:
                    validation_result["is_valid"] = False
                    validation_result["errors"].append(f"Validation error: {e}")
        
        # Additional context-specific validations
        if key == "active_trading_profile":
            if value not in self.config_manager.trading_profiles:
                validation_result["is_valid"] = False
                validation_result["errors"].append(f"Trading profile '{value}' does not exist")
        
        elif key == "active_model_profile":
            if value not in self.config_manager.model_profiles:
                validation_result["is_valid"] = False
                validation_result["errors"].append(f"Model profile '{value}' does not exist")
        
        # Environment-specific validations
        current_env = self.config_manager.dynamic_config.environment
        
        if current_env.value == "production":
            # More strict validation for production
            if key == "enable_real_trading" and value:
                validation_result["warnings"].append("Real trading enabled in production - ensure proper risk management")
            
            if key == "debug_mode" and value:
                validation_result["warnings"].append("Debug mode should be disabled in production")
        
        return validation_result
    
    async def update_config(self, key: str, value: Any, validate: bool = True) -> Dict[str, Any]:
        """Update configuration value with validation and notifications"""
        try:
            # Get current value
            old_value = self.config_manager.get_config(key)
            
            # Validate if requested
            if validate:
                validation_result = self.validate_config_change(key, value)
                if not validation_result["is_valid"]:
                    return {
                        "success": False,
                        "error": "Validation failed",
                        "validation": validation_result
                    }
            
            # Update configuration
            success = self.config_manager.set_config(key, value, persist=True)
            
            if success:
                # Create change event
                change_event = ConfigChangeEvent(key, old_value, value)
                
                # Add to history
                self._add_to_history(change_event)
                
                # Notify listeners
                await self._notify_listeners(change_event)
                
                logger.info(f"✅ Configuration updated: {key} = {value}")
                
                return {
                    "success": True,
                    "change_event": {
                        "change_id": change_event.change_id,
                        "key": change_event.key,
                        "old_value": change_event.old_value,
                        "new_value": change_event.new_value,
                        "timestamp": change_event.timestamp.isoformat()
                    }
                }
            else:
                return {
                    "success": False,
                    "error": "Failed to update configuration"
                }
        
        except Exception as e:
            logger.error(f"❌ Failed to update config {key}: {e}")
            return {
                "success": False,
                "error": f"Failed to update configuration: {e}"
            }
    
    def _add_to_history(self, change_event: ConfigChangeEvent):
        """Add change event to history"""
        self.change_history.append(change_event)
        
        # Limit history size
        if len(self.change_history) > self.max_history_size:
            self.change_history = self.change_history[-self.max_history_size:]
    
    async def _notify_listeners(self, change_event: ConfigChangeEvent):
        """Notify change listeners"""
        for listener in self.change_listeners:
            try:
                if asyncio.iscoroutinefunction(listener):
                    await listener(change_event)
                else:
                    listener(change_event)
            except Exception as e:
                logger.error(f"❌ Error in change listener: {e}")
    
    def add_change_listener(self, listener: Callable[[ConfigChangeEvent], None]):
        """Add configuration change listener"""
        self.change_listeners.append(listener)
        logger.info(f"✅ Added configuration change listener")
    
    def remove_change_listener(self, listener: Callable[[ConfigChangeEvent], None]):
        """Remove configuration change listener"""
        if listener in self.change_listeners:
            self.change_listeners.remove(listener)
            logger.info(f"✅ Removed configuration change listener")
    
    async def bulk_update_config(self, updates: Dict[str, Any], validate: bool = True) -> Dict[str, Any]:
        """Update multiple configuration values"""
        results = {}
        successful_updates = 0
        failed_updates = 0
        
        for key, value in updates.items():
            result = await self.update_config(key, value, validate)
            results[key] = result
            
            if result["success"]:
                successful_updates += 1
            else:
                failed_updates += 1
        
        return {
            "total_updates": len(updates),
            "successful": successful_updates,
            "failed": failed_updates,
            "results": results
        }
    
    async def switch_trading_profile(self, profile_name: str) -> Dict[str, Any]:
        """Switch trading profile with validation"""
        try:
            if profile_name not in self.config_manager.trading_profiles:
                return {
                    "success": False,
                    "error": f"Trading profile '{profile_name}' not found",
                    "available_profiles": list(self.config_manager.trading_profiles.keys())
                }
            
            # Get profile settings
            profile = self.config_manager.trading_profiles[profile_name]
            
            # Update multiple related configurations
            updates = {
                "active_trading_profile": profile_name,
                "max_position_size": profile.max_position_size,
                "max_daily_loss": profile.max_daily_loss,
                "stop_loss_percentage": profile.stop_loss_percentage,
                "take_profit_percentage": profile.take_profit_percentage,
                "model_confidence_threshold": profile.model_confidence_threshold,
                "max_concurrent_trades": profile.max_concurrent_trades
            }
            
            result = await self.bulk_update_config(updates, validate=True)
            
            if result["successful"] > 0:
                logger.info(f"✅ Switched to trading profile: {profile_name}")
                return {
                    "success": True,
                    "profile": profile_name,
                    "updates": result
                }
            else:
                return {
                    "success": False,
                    "error": "Failed to apply profile settings",
                    "updates": result
                }
        
        except Exception as e:
            logger.error(f"❌ Failed to switch trading profile: {e}")
            return {
                "success": False,
                "error": f"Failed to switch trading profile: {e}"
            }
    
    async def switch_model_profile(self, profile_name: str) -> Dict[str, Any]:
        """Switch model profile with validation"""
        try:
            if profile_name not in self.config_manager.model_profiles:
                return {
                    "success": False,
                    "error": f"Model profile '{profile_name}' not found",
                    "available_profiles": list(self.config_manager.model_profiles.keys())
                }
            
            # Get profile settings
            profile = self.config_manager.model_profiles[profile_name]
            
            # Update related configurations
            updates = {
                "active_model_profile": profile_name,
                "model_confidence_threshold": profile.confidence_threshold,
                "model_retraining_hours": profile.retrain_interval_hours,
                "feature_update_interval": profile.feature_update_interval
            }
            
            result = await self.bulk_update_config(updates, validate=True)
            
            if result["successful"] > 0:
                logger.info(f"✅ Switched to model profile: {profile_name}")
                return {
                    "success": True,
                    "profile": profile_name,
                    "updates": result
                }
            else:
                return {
                    "success": False,
                    "error": "Failed to apply profile settings",
                    "updates": result
                }
        
        except Exception as e:
            logger.error(f"❌ Failed to switch model profile: {e}")
            return {
                "success": False,
                "error": f"Failed to switch model profile: {e}"
            }
    
    def get_change_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get configuration change history"""
        recent_changes = self.change_history[-limit:] if limit else self.change_history
        
        return [
            {
                "change_id": change.change_id,
                "key": change.key,
                "old_value": change.old_value,
                "new_value": change.new_value,
                "timestamp": change.timestamp.isoformat()
            }
            for change in reversed(recent_changes)
        ]
    
    async def rollback_change(self, change_id: str) -> Dict[str, Any]:
        """Rollback a configuration change"""
        try:
            # Find the change in history
            change_event = None
            for change in self.change_history:
                if change.change_id == change_id:
                    change_event = change
                    break
            
            if not change_event:
                return {
                    "success": False,
                    "error": f"Change {change_id} not found in history"
                }
            
            # Rollback the change
            result = await self.update_config(
                change_event.key, 
                change_event.old_value, 
                validate=True
            )
            
            if result["success"]:
                logger.info(f"✅ Rolled back change: {change_id}")
                return {
                    "success": True,
                    "message": f"Successfully rolled back change {change_id}",
                    "rollback_result": result
                }
            else:
                return {
                    "success": False,
                    "error": "Failed to rollback change",
                    "rollback_result": result
                }
        
        except Exception as e:
            logger.error(f"❌ Failed to rollback change {change_id}: {e}")
            return {
                "success": False,
                "error": f"Failed to rollback change: {e}"
            }

# Global config service instance
_config_service: Optional[DynamicConfigService] = None

def get_config_service() -> DynamicConfigService:
    """Get global configuration service instance"""
    global _config_service
    if _config_service is None:
        _config_service = DynamicConfigService()
    return _config_service
