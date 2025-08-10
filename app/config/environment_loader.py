#!/usr/bin/env python3
"""
Environment Configuration Loader
Loads environment-specific configurations with template variable substitution
"""

import os
import yaml
import json
from pathlib import Path
from typing import Dict, Any, Optional
import logging
import re
from string import Template

logger = logging.getLogger("longorshort.config.environment")

class EnvironmentConfigLoader:
    """Loads and processes environment-specific configurations"""
    
    def __init__(self, config_dir: str = "app/config/environments"):
        self.config_dir = Path(config_dir)
        self.environment = os.getenv("ENVIRONMENT", "development")
        self._config_cache: Dict[str, Any] = {}
        
    def load_config(self, environment: Optional[str] = None) -> Dict[str, Any]:
        """Load configuration for specified environment"""
        env = environment or self.environment
        
        # Check cache first
        if env in self._config_cache:
            logger.info(f"📁 Loading {env} config from cache")
            return self._config_cache[env]
        
        config_file = self.config_dir / f"{env}.yaml"
        
        if not config_file.exists():
            logger.warning(f"⚠️ Config file not found: {config_file}")
            logger.info(f"🔄 Falling back to development config")
            config_file = self.config_dir / "development.yaml"
            
        if not config_file.exists():
            logger.error(f"❌ No configuration files found in {self.config_dir}")
            return {}
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config_content = f.read()
            
            # Process template variables
            processed_content = self._process_template_variables(config_content)
            
            # Parse YAML
            config = yaml.safe_load(processed_content)
            
            # Cache the config
            self._config_cache[env] = config
            
            logger.info(f"✅ Loaded {env} configuration from {config_file}")
            return config
            
        except Exception as e:
            logger.error(f"❌ Failed to load config from {config_file}: {e}")
            return {}
    
    def _process_template_variables(self, content: str) -> str:
        """Process template variables like {{ VARIABLE_NAME }}"""
        try:
            # Find all template variables
            template_vars = re.findall(r'\{\{\s*([A-Z_][A-Z0-9_]*)\s*\}\}', content)
            
            # Replace with environment variables
            for var in template_vars:
                env_value = os.getenv(var)
                if env_value is not None:
                    content = content.replace(f"{{{{ {var} }}}}", env_value)
                    logger.debug(f"🔄 Replaced template variable: {var}")
                else:
                    logger.warning(f"⚠️ Template variable not found in environment: {var}")
                    # Keep the template variable as-is for now
            
            return content
            
        except Exception as e:
            logger.error(f"❌ Failed to process template variables: {e}")
            return content
    
    def get_config_value(self, key_path: str, environment: Optional[str] = None, default: Any = None) -> Any:
        """Get configuration value using dot notation (e.g., 'database.postgres_host')"""
        config = self.load_config(environment)
        
        try:
            keys = key_path.split('.')
            value = config
            
            for key in keys:
                if isinstance(value, dict) and key in value:
                    value = value[key]
                else:
                    logger.debug(f"🔍 Config key not found: {key_path}")
                    return default
            
            return value
            
        except Exception as e:
            logger.error(f"❌ Failed to get config value for {key_path}: {e}")
            return default
    
    def validate_config(self, environment: Optional[str] = None) -> Dict[str, Any]:
        """Validate configuration and return validation results"""
        env = environment or self.environment
        config = self.load_config(env)
        
        validation_results = {
            "environment": env,
            "is_valid": True,
            "errors": [],
            "warnings": [],
            "missing_variables": []
        }
        
        # Check required sections
        required_sections = ["database", "trading", "security", "logging"]
        for section in required_sections:
            if section not in config:
                validation_results["errors"].append(f"Missing required section: {section}")
                validation_results["is_valid"] = False
        
        # Check for unresolved template variables
        config_str = json.dumps(config)
        unresolved_vars = re.findall(r'\{\{\s*([A-Z_][A-Z0-9_]*)\s*\}\}', config_str)
        
        if unresolved_vars:
            validation_results["missing_variables"] = list(set(unresolved_vars))
            validation_results["warnings"].append(f"Unresolved template variables: {', '.join(unresolved_vars)}")
        
        # Validate database configuration
        if "database" in config:
            db_config = config["database"]
            if not db_config.get("postgres_host"):
                validation_results["errors"].append("Missing database.postgres_host")
                validation_results["is_valid"] = False
            if not db_config.get("postgres_user"):
                validation_results["errors"].append("Missing database.postgres_user")
                validation_results["is_valid"] = False
        
        # Validate trading configuration
        if "trading" in config:
            trading_config = config["trading"]
            if trading_config.get("max_position_size", 0) > 1.0:
                validation_results["warnings"].append("max_position_size > 1.0 (>100% of portfolio)")
            if trading_config.get("max_daily_loss", 0) > 0.5:
                validation_results["warnings"].append("max_daily_loss > 0.5 (>50% of portfolio)")
        
        # Environment-specific validations
        if env == "production":
            # Production should have more restrictive settings
            if config.get("debug_mode", False):
                validation_results["warnings"].append("debug_mode is enabled in production")
            
            # Check for placeholder passwords
            if "trading123" in config_str or "your-secret-key" in config_str:
                validation_results["errors"].append("Default/placeholder credentials detected in production")
                validation_results["is_valid"] = False
        
        logger.info(f"🔍 Config validation for {env}: {'✅ Valid' if validation_results['is_valid'] else '❌ Invalid'}")
        
        return validation_results
    
    def get_all_environments(self) -> List[str]:
        """Get list of all available environments"""
        try:
            env_files = list(self.config_dir.glob("*.yaml"))
            environments = [f.stem for f in env_files]
            return sorted(environments)
        except Exception as e:
            logger.error(f"❌ Failed to get environments: {e}")
            return ["development"]
    
    def reload_config(self, environment: Optional[str] = None):
        """Reload configuration from file"""
        env = environment or self.environment
        if env in self._config_cache:
            del self._config_cache[env]
        return self.load_config(env)
    
    def export_merged_config(self, environment: Optional[str] = None) -> str:
        """Export merged configuration as JSON string"""
        config = self.load_config(environment)
        return json.dumps(config, indent=2)

# Global environment loader instance
_env_loader: Optional[EnvironmentConfigLoader] = None

def get_environment_loader() -> EnvironmentConfigLoader:
    """Get global environment loader instance"""
    global _env_loader
    if _env_loader is None:
        _env_loader = EnvironmentConfigLoader()
    return _env_loader

def load_environment_config(environment: Optional[str] = None) -> Dict[str, Any]:
    """Load configuration for environment"""
    return get_environment_loader().load_config(environment)

def get_env_config_value(key_path: str, environment: Optional[str] = None, default: Any = None) -> Any:
    """Get configuration value using dot notation"""
    return get_environment_loader().get_config_value(key_path, environment, default)
