#!/usr/bin/env python3
"""
Configuration Management API Routes
Dynamic configuration, profiles, and feature flags
"""

from fastapi import APIRouter, HTTPException, Depends, Body
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging

from app.config.config_manager import (
    get_config_manager,
    ConfigurationManager,
    TradingConfigProfile,
    ModelConfigProfile,
    Environment
)
from app.services.config_service import get_config_service, DynamicConfigService

logger = logging.getLogger("longorshort.api.configuration")

router = APIRouter()

async def get_config_manager_dep() -> ConfigurationManager:
    """Dependency to get configuration manager"""
    return get_config_manager()

async def get_config_service_dep() -> DynamicConfigService:
    """Dependency to get dynamic configuration service"""
    return get_config_service()

@router.get("/summary")
async def get_configuration_summary(
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Get complete configuration summary"""
    try:
        summary = config_manager.get_config_summary()
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "configuration": summary
        }
    
    except Exception as e:
        logger.error(f"Failed to get configuration summary: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get configuration: {e}")

@router.get("/profiles/trading")
async def get_trading_profiles(
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Get all trading profiles"""
    try:
        profiles = {
            name: profile.model_dump() 
            for name, profile in config_manager.trading_profiles.items()
        }
        
        return {
            "status": "success",
            "active_profile": config_manager.dynamic_config.active_trading_profile,
            "profiles": profiles
        }
    
    except Exception as e:
        logger.error(f"Failed to get trading profiles: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get trading profiles: {e}")

@router.get("/profiles/trading/{profile_name}")
async def get_trading_profile(
    profile_name: str,
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Get specific trading profile"""
    try:
        if profile_name not in config_manager.trading_profiles:
            raise HTTPException(status_code=404, detail=f"Trading profile '{profile_name}' not found")
        
        profile = config_manager.trading_profiles[profile_name]
        
        return {
            "status": "success",
            "profile": profile.model_dump(),
            "is_active": profile_name == config_manager.dynamic_config.active_trading_profile
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get trading profile {profile_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get trading profile: {e}")

@router.post("/profiles/trading")
async def create_trading_profile(
    profile_data: Dict[str, Any] = Body(...),
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Create new trading profile"""
    try:
        # Validate required fields
        required_fields = ["name", "description", "risk_level", "max_position_size", 
                          "max_daily_loss", "stop_loss_percentage", "take_profit_percentage",
                          "model_confidence_threshold", "transaction_cost", "max_concurrent_trades"]
        
        for field in required_fields:
            if field not in profile_data:
                raise HTTPException(status_code=400, detail=f"Missing required field: {field}")
        
        # Create profile
        profile = TradingConfigProfile(**profile_data)
        
        # Add to manager
        success = config_manager.add_trading_profile(profile)
        
        if success:
            return {
                "status": "success",
                "message": f"Trading profile '{profile.name}' created successfully",
                "profile": profile.model_dump()
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to create trading profile")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create trading profile: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create trading profile: {e}")

@router.put("/profiles/trading/{profile_name}/activate")
async def activate_trading_profile(
    profile_name: str,
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Activate trading profile"""
    try:
        success = config_manager.switch_trading_profile(profile_name)
        
        if success:
            return {
                "status": "success",
                "message": f"Trading profile '{profile_name}' activated",
                "active_profile": profile_name
            }
        else:
            raise HTTPException(status_code=404, detail=f"Trading profile '{profile_name}' not found")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to activate trading profile {profile_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to activate trading profile: {e}")

@router.get("/profiles/model")
async def get_model_profiles(
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Get all model profiles"""
    try:
        profiles = {
            name: profile.model_dump() 
            for name, profile in config_manager.model_profiles.items()
        }
        
        return {
            "status": "success",
            "active_profile": config_manager.dynamic_config.active_model_profile,
            "profiles": profiles
        }
    
    except Exception as e:
        logger.error(f"Failed to get model profiles: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get model profiles: {e}")

@router.get("/profiles/model/{profile_name}")
async def get_model_profile(
    profile_name: str,
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Get specific model profile"""
    try:
        if profile_name not in config_manager.model_profiles:
            raise HTTPException(status_code=404, detail=f"Model profile '{profile_name}' not found")
        
        profile = config_manager.model_profiles[profile_name]
        
        return {
            "status": "success",
            "profile": profile.model_dump(),
            "is_active": profile_name == config_manager.dynamic_config.active_model_profile
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get model profile {profile_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get model profile: {e}")

@router.put("/profiles/model/{profile_name}/activate")
async def activate_model_profile(
    profile_name: str,
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Activate model profile"""
    try:
        success = config_manager.switch_model_profile(profile_name)
        
        if success:
            return {
                "status": "success",
                "message": f"Model profile '{profile_name}' activated",
                "active_profile": profile_name
            }
        else:
            raise HTTPException(status_code=404, detail=f"Model profile '{profile_name}' not found")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to activate model profile {profile_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to activate model profile: {e}")

@router.get("/feature-flags")
async def get_feature_flags(
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Get all feature flags"""
    try:
        feature_flags = {
            "real_trading": config_manager.dynamic_config.enable_real_trading,
            "paper_trading": config_manager.dynamic_config.enable_paper_trading,
            "ml_predictions": config_manager.dynamic_config.enable_ml_predictions,
            "websocket_streaming": config_manager.dynamic_config.enable_websocket_streaming,
            "email_alerts": config_manager.dynamic_config.enable_email_alerts,
            "telegram_alerts": config_manager.dynamic_config.enable_telegram_alerts,
            "metrics_collection": config_manager.dynamic_config.enable_metrics_collection
        }
        
        return {
            "status": "success",
            "feature_flags": feature_flags
        }
    
    except Exception as e:
        logger.error(f"Failed to get feature flags: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get feature flags: {e}")

@router.put("/feature-flags/{feature_name}")
async def toggle_feature_flag(
    feature_name: str,
    enabled: bool = Body(..., embed=True),
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Toggle feature flag"""
    try:
        # Validate feature name
        valid_features = [
            "real_trading", "paper_trading", "ml_predictions", 
            "websocket_streaming", "email_alerts", "telegram_alerts", 
            "metrics_collection"
        ]
        
        if feature_name not in valid_features:
            raise HTTPException(status_code=400, detail=f"Invalid feature name: {feature_name}")
        
        # Toggle feature
        if enabled:
            success = config_manager.enable_feature(feature_name)
        else:
            success = config_manager.disable_feature(feature_name)
        
        if success:
            return {
                "status": "success",
                "message": f"Feature '{feature_name}' {'enabled' if enabled else 'disabled'}",
                "feature": feature_name,
                "enabled": enabled
            }
        else:
            raise HTTPException(status_code=500, detail=f"Failed to toggle feature {feature_name}")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to toggle feature {feature_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to toggle feature: {e}")

@router.get("/dynamic")
async def get_dynamic_config(
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Get dynamic configuration"""
    try:
        dynamic_config = config_manager.dynamic_config.model_dump()
        
        return {
            "status": "success",
            "dynamic_config": dynamic_config
        }
    
    except Exception as e:
        logger.error(f"Failed to get dynamic config: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get dynamic config: {e}")

@router.put("/dynamic/{config_key}")
async def update_dynamic_config(
    config_key: str,
    value: Any = Body(..., embed=True),
    persist: bool = Body(default=False, embed=True),
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Update dynamic configuration value"""
    try:
        success = config_manager.set_config(config_key, value, persist=persist)
        
        if success:
            return {
                "status": "success",
                "message": f"Configuration '{config_key}' updated",
                "key": config_key,
                "value": value,
                "persisted": persist
            }
        else:
            raise HTTPException(status_code=500, detail=f"Failed to update configuration {config_key}")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update dynamic config {config_key}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to update configuration: {e}")

@router.post("/export")
async def export_configuration(
    format: str = Body(default="json", embed=True),
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Export configuration"""
    try:
        if format not in ["json", "yaml"]:
            raise HTTPException(status_code=400, detail="Format must be 'json' or 'yaml'")
        
        config_data = config_manager.export_config(format)
        
        return {
            "status": "success",
            "format": format,
            "config_data": config_data,
            "exported_at": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to export configuration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to export configuration: {e}")

@router.post("/import")
async def import_configuration(
    config_data: str = Body(...),
    format: str = Body(default="json"),
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Import configuration"""
    try:
        if format not in ["json", "yaml"]:
            raise HTTPException(status_code=400, detail="Format must be 'json' or 'yaml'")
        
        success = config_manager.import_config(config_data, format)
        
        if success:
            return {
                "status": "success",
                "message": "Configuration imported successfully",
                "imported_at": datetime.now().isoformat()
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to import configuration")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to import configuration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to import configuration: {e}")

@router.post("/reset")
async def reset_configuration(
    confirm: bool = Body(..., embed=True),
    config_manager: ConfigurationManager = Depends(get_config_manager_dep)
):
    """Reset configuration to defaults"""
    try:
        if not confirm:
            raise HTTPException(status_code=400, detail="Confirmation required to reset configuration")
        
        # Reset to defaults
        config_manager._load_default_profiles()
        config_manager._load_dynamic_config()
        
        return {
            "status": "success",
            "message": "Configuration reset to defaults",
            "reset_at": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to reset configuration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to reset configuration: {e}")

@router.put("/profiles/trading/{profile_name}/switch")
async def switch_trading_profile_dynamic(
    profile_name: str,
    config_service: DynamicConfigService = Depends(get_config_service_dep)
):
    """Switch trading profile with dynamic updates"""
    try:
        result = await config_service.switch_trading_profile(profile_name)
        
        if result["success"]:
            return {
                "status": "success",
                "message": f"Switched to trading profile: {profile_name}",
                "profile": profile_name,
                "updates": result["updates"]
            }
        else:
            raise HTTPException(status_code=400, detail=result["error"])
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to switch trading profile dynamically: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to switch trading profile: {e}")

@router.put("/profiles/model/{profile_name}/switch")
async def switch_model_profile_dynamic(
    profile_name: str,
    config_service: DynamicConfigService = Depends(get_config_service_dep)
):
    """Switch model profile with dynamic updates"""
    try:
        result = await config_service.switch_model_profile(profile_name)
        
        if result["success"]:
            return {
                "status": "success",
                "message": f"Switched to model profile: {profile_name}",
                "profile": profile_name,
                "updates": result["updates"]
            }
        else:
            raise HTTPException(status_code=400, detail=result["error"])
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to switch model profile dynamically: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to switch model profile: {e}")

@router.put("/dynamic/{config_key}/update")
async def update_dynamic_config_validated(
    config_key: str,
    value: Any = Body(..., embed=True),
    validate: bool = Body(default=True, embed=True),
    config_service: DynamicConfigService = Depends(get_config_service_dep)
):
    """Update dynamic configuration with validation"""
    try:
        result = await config_service.update_config(config_key, value, validate)
        
        if result["success"]:
            return {
                "status": "success",
                "message": f"Configuration '{config_key}' updated successfully",
                "change_event": result["change_event"]
            }
        else:
            raise HTTPException(status_code=400, detail=result.get("error", "Update failed"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update dynamic config {config_key}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to update configuration: {e}")

@router.post("/bulk-update")
async def bulk_update_configuration(
    updates: Dict[str, Any] = Body(...),
    validate: bool = Body(default=True, embed=True),
    config_service: DynamicConfigService = Depends(get_config_service_dep)
):
    """Bulk update multiple configuration values"""
    try:
        result = await config_service.bulk_update_config(updates, validate)
        
        return {
            "status": "success",
            "message": f"Bulk update completed: {result['successful']} successful, {result['failed']} failed",
            "summary": {
                "total": result["total_updates"],
                "successful": result["successful"],
                "failed": result["failed"]
            },
            "results": result["results"]
        }
    
    except Exception as e:
        logger.error(f"Failed to bulk update configuration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to bulk update: {e}")

@router.get("/change-history")
async def get_configuration_change_history(
    limit: int = 50,
    config_service: DynamicConfigService = Depends(get_config_service_dep)
):
    """Get configuration change history"""
    try:
        history = config_service.get_change_history(limit)
        
        return {
            "status": "success",
            "total_changes": len(history),
            "changes": history
        }
    
    except Exception as e:
        logger.error(f"Failed to get change history: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get change history: {e}")

@router.post("/rollback/{change_id}")
async def rollback_configuration_change(
    change_id: str,
    config_service: DynamicConfigService = Depends(get_config_service_dep)
):
    """Rollback a configuration change"""
    try:
        result = await config_service.rollback_change(change_id)
        
        if result["success"]:
            return {
                "status": "success",
                "message": result["message"],
                "change_id": change_id
            }
        else:
            raise HTTPException(status_code=400, detail=result["error"])
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to rollback change {change_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to rollback change: {e}")

@router.get("/validation-rules")
async def get_validation_rules(
    config_service: DynamicConfigService = Depends(get_config_service_dep)
):
    """Get configuration validation rules"""
    try:
        rules = {}
        for key, rule_list in config_service.validation_rules.items():
            rules[key] = [rule.error_message for rule in rule_list]
        
        return {
            "status": "success",
            "validation_rules": rules
        }
    
    except Exception as e:
        logger.error(f"Failed to get validation rules: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get validation rules: {e}")

@router.post("/validate")
async def validate_configuration_value(
    key: str = Body(...),
    value: Any = Body(...),
    config_service: DynamicConfigService = Depends(get_config_service_dep)
):
    """Validate a configuration value without updating"""
    try:
        validation_result = config_service.validate_config_change(key, value)
        
        return {
            "status": "success",
            "key": key,
            "value": value,
            "validation": validation_result
        }
    
    except Exception as e:
        logger.error(f"Failed to validate configuration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to validate configuration: {e}")

@router.get("/templates")
async def get_configuration_templates():
    """Get configuration templates"""
    templates = {
        "trading_profiles": {
            "day_trader": {
                "name": "day_trader",
                "description": "High frequency day trading",
                "risk_level": "aggressive",
                "max_position_size": 0.15,
                "max_daily_loss": 0.08,
                "stop_loss_percentage": 0.02,
                "take_profit_percentage": 0.04,
                "model_confidence_threshold": 0.6,
                "transaction_cost": 0.001,
                "max_concurrent_trades": 10
            },
            "swing_trader": {
                "name": "swing_trader",
                "description": "Medium-term swing trading",
                "risk_level": "moderate",
                "max_position_size": 0.08,
                "max_daily_loss": 0.04,
                "stop_loss_percentage": 0.03,
                "take_profit_percentage": 0.07,
                "model_confidence_threshold": 0.7,
                "transaction_cost": 0.001,
                "max_concurrent_trades": 4
            },
            "hodler": {
                "name": "hodler",
                "description": "Long-term position holding",
                "risk_level": "conservative",
                "max_position_size": 0.25,
                "max_daily_loss": 0.02,
                "stop_loss_percentage": 0.1,
                "take_profit_percentage": 0.2,
                "model_confidence_threshold": 0.85,
                "transaction_cost": 0.001,
                "max_concurrent_trades": 2
            }
        },
        "model_profiles": {
            "high_accuracy": {
                "name": "high_accuracy",
                "model_type": "xgboost",
                "model_path": "models/advanced_xgb_model.joblib",
                "scaler_path": "models/advanced_scaler.joblib",
                "feature_selector_path": "models/feature_selector.joblib",
                "confidence_threshold": 0.85,
                "retrain_interval_hours": 6,
                "feature_update_interval": 15
            },
            "balanced": {
                "name": "balanced",
                "model_type": "xgboost",
                "model_path": "models/advanced_xgb_model.joblib",
                "scaler_path": "models/advanced_scaler.joblib",
                "feature_selector_path": "models/feature_selector.joblib",
                "confidence_threshold": 0.65,
                "retrain_interval_hours": 24,
                "feature_update_interval": 60
            }
        }
    }
    
    return {
        "status": "success",
        "templates": templates
    }
