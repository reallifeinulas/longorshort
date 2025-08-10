#!/usr/bin/env python3
"""
Advanced Health Check System
Comprehensive system health monitoring with dependency checks
"""

import asyncio
import time
import psutil
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass
import logging
import redis
import asyncpg
from pathlib import Path

from app.monitoring.metrics_collector import get_metrics_collector, MetricType

logger = logging.getLogger("longorshort.monitoring.health")

class HealthStatus(str, Enum):
    """Health check status levels"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"

@dataclass
class HealthCheck:
    """Individual health check result"""
    name: str
    status: HealthStatus
    message: str
    response_time_ms: float
    timestamp: datetime
    details: Dict[str, Any] = None

class HealthChecker:
    """Advanced health monitoring system"""
    
    def __init__(self):
        self.metrics = get_metrics_collector()
        self.checks: Dict[str, Callable] = {}
        self.last_results: Dict[str, HealthCheck] = {}
        self.critical_checks = {"database", "redis", "filesystem", "memory"}
        
        # Register default health checks
        self._register_default_checks()
    
    def _register_default_checks(self):
        """Register default health checks"""
        self.checks.update({
            "system_resources": self._check_system_resources,
            "database": self._check_database,
            "redis": self._check_redis,
            "filesystem": self._check_filesystem,
            "memory": self._check_memory,
            "cpu": self._check_cpu,
            "ml_models": self._check_ml_models,
            "api_health": self._check_api_health,
            "configuration": self._check_configuration
        })
    
    async def run_health_check(self, check_name: str) -> HealthCheck:
        """Run a specific health check"""
        if check_name not in self.checks:
            return HealthCheck(
                name=check_name,
                status=HealthStatus.UNKNOWN,
                message=f"Health check '{check_name}' not found",
                response_time_ms=0,
                timestamp=datetime.now()
            )
        
        start_time = time.time()
        
        try:
            check_func = self.checks[check_name]
            
            if asyncio.iscoroutinefunction(check_func):
                result = await check_func()
            else:
                result = check_func()
            
            response_time_ms = (time.time() - start_time) * 1000
            
            health_check = HealthCheck(
                name=check_name,
                status=result.get("status", HealthStatus.HEALTHY),
                message=result.get("message", "OK"),
                response_time_ms=response_time_ms,
                timestamp=datetime.now(),
                details=result.get("details", {})
            )
            
            # Update metrics
            self.metrics.record_timing(
                "health_check_duration",
                response_time_ms,
                labels={"check": check_name}
            )
            
            self.metrics.set_gauge(
                f"health_check_{check_name}_status",
                1 if health_check.status == HealthStatus.HEALTHY else 0
            )
            
            self.last_results[check_name] = health_check
            return health_check
            
        except Exception as e:
            response_time_ms = (time.time() - start_time) * 1000
            
            logger.error(f"❌ Health check '{check_name}' failed: {e}")
            
            health_check = HealthCheck(
                name=check_name,
                status=HealthStatus.UNHEALTHY,
                message=f"Health check failed: {str(e)}",
                response_time_ms=response_time_ms,
                timestamp=datetime.now(),
                details={"error": str(e), "error_type": type(e).__name__}
            )
            
            self.last_results[check_name] = health_check
            return health_check
    
    async def run_all_health_checks(self) -> Dict[str, HealthCheck]:
        """Run all registered health checks"""
        results = {}
        
        # Run checks concurrently
        tasks = [
            self.run_health_check(check_name) 
            for check_name in self.checks.keys()
        ]
        
        health_checks = await asyncio.gather(*tasks, return_exceptions=True)
        
        for i, result in enumerate(health_checks):
            check_name = list(self.checks.keys())[i]
            
            if isinstance(result, Exception):
                results[check_name] = HealthCheck(
                    name=check_name,
                    status=HealthStatus.UNHEALTHY,
                    message=f"Check failed: {result}",
                    response_time_ms=0,
                    timestamp=datetime.now()
                )
            else:
                results[check_name] = result
        
        return results
    
    def _check_system_resources(self) -> Dict[str, Any]:
        """Check system resource usage"""
        try:
            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            # Determine status based on resource usage
            status = HealthStatus.HEALTHY
            messages = []
            
            if cpu_percent > 90:
                status = HealthStatus.UNHEALTHY
                messages.append(f"High CPU usage: {cpu_percent}%")
            elif cpu_percent > 80:
                status = HealthStatus.DEGRADED
                messages.append(f"Elevated CPU usage: {cpu_percent}%")
            
            if memory.percent > 95:
                status = HealthStatus.UNHEALTHY
                messages.append(f"Critical memory usage: {memory.percent}%")
            elif memory.percent > 85:
                status = HealthStatus.DEGRADED
                messages.append(f"High memory usage: {memory.percent}%")
            
            disk_percent = (disk.used / disk.total) * 100
            if disk_percent > 95:
                status = HealthStatus.UNHEALTHY
                messages.append(f"Critical disk usage: {disk_percent:.1f}%")
            elif disk_percent > 90:
                status = HealthStatus.DEGRADED
                messages.append(f"High disk usage: {disk_percent:.1f}%")
            
            message = "; ".join(messages) if messages else "System resources OK"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "cpu_percent": cpu_percent,
                    "memory_percent": memory.percent,
                    "memory_available_gb": memory.available / 1024**3,
                    "disk_percent": disk_percent,
                    "disk_free_gb": disk.free / 1024**3
                }
            }
            
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY,
                "message": f"Failed to check system resources: {e}",
                "details": {"error": str(e)}
            }
    
    async def _check_database(self) -> Dict[str, Any]:
        """Check database connectivity and performance"""
        try:
            from app.config.settings import get_settings
            settings = get_settings()
            
            start_time = time.time()
            
            # Test connection
            conn = await asyncpg.connect(settings.database.postgres_url)
            
            # Test query
            result = await conn.fetchrow("SELECT 1 as test, NOW() as timestamp")
            
            # Check connection count
            connections_result = await conn.fetchrow(
                "SELECT count(*) as active_connections FROM pg_stat_activity"
            )
            
            await conn.close()
            
            query_time_ms = (time.time() - start_time) * 1000
            active_connections = connections_result['active_connections']
            
            # Determine status
            status = HealthStatus.HEALTHY
            messages = []
            
            if query_time_ms > 1000:  # > 1 second
                status = HealthStatus.DEGRADED
                messages.append(f"Slow database response: {query_time_ms:.1f}ms")
            
            if active_connections > 80:  # Assume max 100 connections
                status = HealthStatus.DEGRADED
                messages.append(f"High connection count: {active_connections}")
            
            message = "; ".join(messages) if messages else "Database OK"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "query_time_ms": query_time_ms,
                    "active_connections": active_connections,
                    "test_result": dict(result) if result else None
                }
            }
            
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY,
                "message": f"Database connection failed: {e}",
                "details": {"error": str(e)}
            }
    
    async def _check_redis(self) -> Dict[str, Any]:
        """Check Redis connectivity and performance"""
        try:
            from app.config.settings import get_settings
            settings = get_settings()
            
            start_time = time.time()
            
            # Test Redis connection
            redis_client = redis.from_url(settings.database.redis_url)
            
            # Test ping
            await asyncio.get_event_loop().run_in_executor(
                None, redis_client.ping
            )
            
            # Test set/get
            test_key = "health_check_test"
            test_value = f"test_{int(time.time())}"
            
            await asyncio.get_event_loop().run_in_executor(
                None, redis_client.set, test_key, test_value, "EX", 60
            )
            
            retrieved_value = await asyncio.get_event_loop().run_in_executor(
                None, redis_client.get, test_key
            )
            
            # Get Redis info
            redis_info = await asyncio.get_event_loop().run_in_executor(
                None, redis_client.info
            )
            
            redis_client.close()
            
            response_time_ms = (time.time() - start_time) * 1000
            
            # Verify test
            if retrieved_value.decode() != test_value:
                return {
                    "status": HealthStatus.UNHEALTHY,
                    "message": "Redis set/get test failed",
                    "details": {"expected": test_value, "got": retrieved_value.decode()}
                }
            
            # Check performance
            status = HealthStatus.HEALTHY
            message = "Redis OK"
            
            if response_time_ms > 100:  # > 100ms
                status = HealthStatus.DEGRADED
                message = f"Slow Redis response: {response_time_ms:.1f}ms"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "response_time_ms": response_time_ms,
                    "connected_clients": redis_info.get("connected_clients", 0),
                    "used_memory_human": redis_info.get("used_memory_human", "unknown"),
                    "keyspace_hits": redis_info.get("keyspace_hits", 0),
                    "keyspace_misses": redis_info.get("keyspace_misses", 0)
                }
            }
            
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY,
                "message": f"Redis connection failed: {e}",
                "details": {"error": str(e)}
            }
    
    def _check_filesystem(self) -> Dict[str, Any]:
        """Check filesystem health"""
        try:
            # Check critical directories
            critical_paths = [
                Path("models"),
                Path("data"),
                Path("logs"),
                Path("app/config")
            ]
            
            issues = []
            
            for path in critical_paths:
                if not path.exists():
                    issues.append(f"Missing directory: {path}")
                elif not path.is_dir():
                    issues.append(f"Path is not a directory: {path}")
                else:
                    # Check write permissions
                    test_file = path / ".health_check_test"
                    try:
                        test_file.write_text("test")
                        test_file.unlink()
                    except Exception as e:
                        issues.append(f"Cannot write to {path}: {e}")
            
            # Check model files
            model_files = [
                Path("models/advanced_xgb_model.joblib"),
                Path("models/advanced_scaler.joblib"),
                Path("models/feature_selector.joblib")
            ]
            
            missing_models = []
            for model_file in model_files:
                if not model_file.exists():
                    missing_models.append(str(model_file))
            
            if missing_models:
                issues.append(f"Missing model files: {', '.join(missing_models)}")
            
            status = HealthStatus.HEALTHY if not issues else HealthStatus.DEGRADED
            message = "Filesystem OK" if not issues else f"Issues: {'; '.join(issues)}"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "critical_paths_checked": len(critical_paths),
                    "model_files_checked": len(model_files),
                    "issues": issues
                }
            }
            
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY,
                "message": f"Filesystem check failed: {e}",
                "details": {"error": str(e)}
            }
    
    def _check_memory(self) -> Dict[str, Any]:
        """Check memory usage and availability"""
        try:
            memory = psutil.virtual_memory()
            swap = psutil.swap_memory()
            
            status = HealthStatus.HEALTHY
            messages = []
            
            # Check memory usage
            if memory.percent > 95:
                status = HealthStatus.UNHEALTHY
                messages.append(f"Critical memory usage: {memory.percent:.1f}%")
            elif memory.percent > 85:
                status = HealthStatus.DEGRADED
                messages.append(f"High memory usage: {memory.percent:.1f}%")
            
            # Check swap usage
            if swap.percent > 50:
                status = HealthStatus.DEGRADED
                messages.append(f"High swap usage: {swap.percent:.1f}%")
            
            # Check available memory
            available_gb = memory.available / 1024**3
            if available_gb < 0.5:  # Less than 500MB
                status = HealthStatus.UNHEALTHY
                messages.append(f"Low available memory: {available_gb:.1f}GB")
            
            message = "; ".join(messages) if messages else "Memory OK"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "memory_percent": memory.percent,
                    "memory_available_gb": available_gb,
                    "memory_total_gb": memory.total / 1024**3,
                    "swap_percent": swap.percent,
                    "swap_used_gb": swap.used / 1024**3
                }
            }
            
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY,
                "message": f"Memory check failed: {e}",
                "details": {"error": str(e)}
            }
    
    def _check_cpu(self) -> Dict[str, Any]:
        """Check CPU usage and load"""
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            load_avg = psutil.getloadavg() if hasattr(psutil, 'getloadavg') else (0, 0, 0)
            
            status = HealthStatus.HEALTHY
            messages = []
            
            # Check CPU usage
            if cpu_percent > 95:
                status = HealthStatus.UNHEALTHY
                messages.append(f"Critical CPU usage: {cpu_percent:.1f}%")
            elif cpu_percent > 80:
                status = HealthStatus.DEGRADED
                messages.append(f"High CPU usage: {cpu_percent:.1f}%")
            
            # Check load average
            if load_avg[0] > cpu_count * 2:  # Load > 2x CPU count
                status = HealthStatus.DEGRADED
                messages.append(f"High load average: {load_avg[0]:.2f}")
            
            message = "; ".join(messages) if messages else "CPU OK"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "cpu_percent": cpu_percent,
                    "cpu_count": cpu_count,
                    "load_1min": load_avg[0],
                    "load_5min": load_avg[1],
                    "load_15min": load_avg[2]
                }
            }
            
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY,
                "message": f"CPU check failed: {e}",
                "details": {"error": str(e)}
            }
    
    def _check_ml_models(self) -> Dict[str, Any]:
        """Check ML model availability and health"""
        try:
            from pathlib import Path
            
            model_files = {
                "xgboost_model": Path("models/advanced_xgb_model.joblib"),
                "scaler": Path("models/advanced_scaler.joblib"),
                "feature_selector": Path("models/feature_selector.joblib")
            }
            
            model_status = {}
            issues = []
            
            for model_name, model_path in model_files.items():
                if model_path.exists():
                    size_mb = model_path.stat().st_size / 1024**2
                    model_status[model_name] = {
                        "exists": True,
                        "size_mb": round(size_mb, 2),
                        "modified": datetime.fromtimestamp(model_path.stat().st_mtime).isoformat()
                    }
                else:
                    model_status[model_name] = {"exists": False}
                    issues.append(f"Missing {model_name}: {model_path}")
            
            # Check if we can load the models (basic test)
            try:
                import joblib
                xgb_path = model_files["xgboost_model"]
                if xgb_path.exists():
                    # Just check if it can be opened (don't fully load)
                    with open(xgb_path, 'rb') as f:
                        f.read(100)  # Read first 100 bytes
                    model_status["xgboost_model"]["loadable"] = True
                else:
                    model_status["xgboost_model"]["loadable"] = False
            except Exception as e:
                model_status["xgboost_model"]["loadable"] = False
                issues.append(f"XGBoost model not loadable: {e}")
            
            status = HealthStatus.HEALTHY if not issues else HealthStatus.DEGRADED
            if len(issues) >= len(model_files):
                status = HealthStatus.UNHEALTHY
            
            message = "ML models OK" if not issues else f"Issues: {'; '.join(issues)}"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "models": model_status,
                    "total_models": len(model_files),
                    "available_models": sum(1 for s in model_status.values() if s.get("exists", False))
                }
            }
            
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY,
                "message": f"ML models check failed: {e}",
                "details": {"error": str(e)}
            }
    
    def _check_api_health(self) -> Dict[str, Any]:
        """Check API health based on recent metrics"""
        try:
            # Get recent API metrics
            total_requests = self.metrics.get_metric_value("api_requests_total") or 0
            total_errors = self.metrics.get_metric_value("api_errors_total") or 0
            
            # Calculate error rate
            error_rate = (total_errors / total_requests * 100) if total_requests > 0 else 0
            
            # Get response time stats
            response_time_stats = self.metrics.get_histogram_stats("api_response_time_duration_ms")
            avg_response_time = response_time_stats.get("avg", 0)
            
            status = HealthStatus.HEALTHY
            messages = []
            
            # Check error rate
            if error_rate > 10:  # > 10%
                status = HealthStatus.UNHEALTHY
                messages.append(f"High error rate: {error_rate:.1f}%")
            elif error_rate > 5:  # > 5%
                status = HealthStatus.DEGRADED
                messages.append(f"Elevated error rate: {error_rate:.1f}%")
            
            # Check response time
            if avg_response_time > 2000:  # > 2 seconds
                status = HealthStatus.DEGRADED
                messages.append(f"Slow response time: {avg_response_time:.1f}ms")
            
            message = "; ".join(messages) if messages else "API health OK"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "total_requests": total_requests,
                    "total_errors": total_errors,
                    "error_rate_percent": round(error_rate, 2),
                    "avg_response_time_ms": round(avg_response_time, 2),
                    "response_time_stats": response_time_stats
                }
            }
            
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY,
                "message": f"API health check failed: {e}",
                "details": {"error": str(e)}
            }
    
    def _check_configuration(self) -> Dict[str, Any]:
        """Check configuration system health"""
        try:
            from app.config.config_manager import get_config_manager
            
            config_manager = get_config_manager()
            
            # Check if config manager is initialized
            if not config_manager.dynamic_config:
                return {
                    "status": HealthStatus.UNHEALTHY,
                    "message": "Configuration manager not initialized",
                    "details": {"error": "dynamic_config is None"}
                }
            
            # Check profile availability
            trading_profiles = len(config_manager.trading_profiles)
            model_profiles = len(config_manager.model_profiles)
            
            # Check active profiles
            active_trading = config_manager.dynamic_config.active_trading_profile
            active_model = config_manager.dynamic_config.active_model_profile
            
            issues = []
            
            if active_trading not in config_manager.trading_profiles:
                issues.append(f"Active trading profile '{active_trading}' not found")
            
            if active_model not in config_manager.model_profiles:
                issues.append(f"Active model profile '{active_model}' not found")
            
            status = HealthStatus.HEALTHY if not issues else HealthStatus.DEGRADED
            message = "Configuration OK" if not issues else f"Issues: {'; '.join(issues)}"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "trading_profiles": trading_profiles,
                    "model_profiles": model_profiles,
                    "active_trading_profile": active_trading,
                    "active_model_profile": active_model,
                    "environment": config_manager.dynamic_config.environment.value
                }
            }
            
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY,
                "message": f"Configuration check failed: {e}",
                "details": {"error": str(e)}
            }
    
    def get_overall_health(self) -> Dict[str, Any]:
        """Get overall system health status"""
        if not self.last_results:
            return {
                "status": HealthStatus.UNKNOWN,
                "message": "No health checks have been run",
                "summary": {}
            }
        
        # Count statuses
        healthy_count = sum(1 for r in self.last_results.values() if r.status == HealthStatus.HEALTHY)
        degraded_count = sum(1 for r in self.last_results.values() if r.status == HealthStatus.DEGRADED)
        unhealthy_count = sum(1 for r in self.last_results.values() if r.status == HealthStatus.UNHEALTHY)
        
        # Determine overall status
        overall_status = HealthStatus.HEALTHY
        
        # Check if any critical checks are unhealthy
        critical_unhealthy = any(
            self.last_results.get(check, HealthCheck("", HealthStatus.UNKNOWN, "", 0, datetime.now())).status == HealthStatus.UNHEALTHY
            for check in self.critical_checks
            if check in self.last_results
        )
        
        if critical_unhealthy or unhealthy_count > 0:
            overall_status = HealthStatus.UNHEALTHY
        elif degraded_count > 0:
            overall_status = HealthStatus.DEGRADED
        
        return {
            "status": overall_status,
            "message": f"{healthy_count} healthy, {degraded_count} degraded, {unhealthy_count} unhealthy",
            "summary": {
                "total_checks": len(self.last_results),
                "healthy": healthy_count,
                "degraded": degraded_count,
                "unhealthy": unhealthy_count,
                "last_check_time": max(r.timestamp for r in self.last_results.values()).isoformat()
            },
            "critical_systems_healthy": not critical_unhealthy
        }

# Global health checker instance
_health_checker: Optional[HealthChecker] = None

def get_health_checker() -> HealthChecker:
    """Get global health checker instance"""
    global _health_checker
    if _health_checker is None:
        _health_checker = HealthChecker()
    return _health_checker
