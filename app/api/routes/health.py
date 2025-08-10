"""
Health Check API Routes
System monitoring and status endpoints
"""

from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime
import psutil
import asyncio
from typing import Dict, Any

from app.database.connection import DatabaseManager

router = APIRouter()

@router.get("/")
async def health_check():
    """
    Basic health check endpoint
    """
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "LongOrShort Trading API",
        "version": "1.0.0"
    }

@router.get("/detailed")
async def detailed_health_check(request):
    """
    Detailed health check with database and system metrics
    """
    health_data = {
        "timestamp": datetime.utcnow().isoformat(),
        "service": "LongOrShort Trading API",
        "version": "1.0.0",
        "status": "healthy",
        "checks": {}
    }
    
    try:
        # Database health
        if hasattr(request.app.state, 'db'):
            db_health = await request.app.state.db.health_check()
            health_data["checks"]["database"] = db_health
        else:
            health_data["checks"]["database"] = {"status": "not_initialized"}
        
        # System metrics
        health_data["checks"]["system"] = {
            "cpu_usage": psutil.cpu_percent(interval=1),
            "memory_usage": psutil.virtual_memory().percent,
            "disk_usage": psutil.disk_usage('/').percent,
            "uptime_seconds": psutil.boot_time()
        }
        
        # WebSocket connections
        if hasattr(request.app.state, 'websocket_manager'):
            ws_manager = request.app.state.websocket_manager
            health_data["checks"]["websockets"] = {
                "active_connections": ws_manager.get_connection_count(),
                "status": "healthy"
            }
        
        # Market data service
        if hasattr(request.app.state, 'market_data_service'):
            market_service = request.app.state.market_data_service
            health_data["checks"]["market_data"] = {
                "status": "running" if market_service.is_running else "stopped",
                "subscribed_symbols": len(market_service.subscribed_symbols) if hasattr(market_service, 'subscribed_symbols') else 0
            }
        
        # Overall status determination
        failed_checks = []
        for service, check in health_data["checks"].items():
            if isinstance(check, dict):
                if check.get("status") in ["unhealthy", "error", "not_initialized"]:
                    failed_checks.append(service)
                elif service == "database":
                    # Check sub-services
                    for db_service, db_check in check.items():
                        if isinstance(db_check, dict) and db_check.get("status") == "unhealthy":
                            failed_checks.append(f"{service}_{db_service}")
        
        if failed_checks:
            health_data["status"] = "degraded"
            health_data["failed_checks"] = failed_checks
        
        return health_data
        
    except Exception as e:
        return {
            "status": "error",
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(e)
        }

@router.get("/metrics")
async def get_metrics():
    """
    Prometheus-style metrics endpoint
    """
    try:
        metrics = {
            # System metrics
            "system_cpu_usage": psutil.cpu_percent(),
            "system_memory_usage": psutil.virtual_memory().percent,
            "system_disk_usage": psutil.disk_usage('/').percent,
            
            # Process metrics
            "process_memory_mb": psutil.Process().memory_info().rss / 1024 / 1024,
            "process_cpu_percent": psutil.Process().cpu_percent(),
            
            # Custom metrics (to be populated by other services)
            "trading_active_positions": 0,
            "trading_total_trades": 0,
            "websocket_active_connections": 0,
            "market_data_updates_per_minute": 0,
        }
        
        return metrics
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get metrics: {e}")

@router.get("/liveness")
async def liveness_probe():
    """
    Kubernetes liveness probe endpoint
    """
    return {"status": "alive", "timestamp": datetime.utcnow().isoformat()}

@router.get("/readiness")
async def readiness_probe(request):
    """
    Kubernetes readiness probe endpoint
    """
    try:
        # Check critical components
        ready = True
        checks = {}
        
        # Database connectivity
        if hasattr(request.app.state, 'db'):
            db_health = await request.app.state.db.health_check()
            postgres_healthy = db_health.get("postgres", {}).get("status") == "healthy"
            redis_healthy = db_health.get("redis", {}).get("status") == "healthy"
            
            checks["database"] = postgres_healthy and redis_healthy
            if not checks["database"]:
                ready = False
        else:
            checks["database"] = False
            ready = False
        
        # Market data service
        if hasattr(request.app.state, 'market_data_service'):
            checks["market_data_service"] = True
        else:
            checks["market_data_service"] = False
            ready = False
        
        status_code = 200 if ready else 503
        return {
            "status": "ready" if ready else "not_ready",
            "timestamp": datetime.utcnow().isoformat(),
            "checks": checks
        }
        
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Readiness check failed: {e}")
