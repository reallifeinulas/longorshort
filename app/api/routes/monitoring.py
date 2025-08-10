#!/usr/bin/env python3
"""
Monitoring API Routes
Real-time monitoring, metrics, and health checks
"""

from fastapi import APIRouter, HTTPException, Query, Depends
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import logging

from app.monitoring.metrics_collector import get_metrics_collector, MetricsCollector
from app.monitoring.health_checker import get_health_checker, HealthChecker, HealthStatus

logger = logging.getLogger("longorshort.api.monitoring")

router = APIRouter()

async def get_metrics_collector_dep() -> MetricsCollector:
    """Dependency to get metrics collector"""
    return get_metrics_collector()

async def get_health_checker_dep() -> HealthChecker:
    """Dependency to get health checker"""
    return get_health_checker()

@router.get("/health")
async def get_health_status(
    health_checker: HealthChecker = Depends(get_health_checker_dep)
):
    """Get overall system health status"""
    try:
        overall_health = health_checker.get_overall_health()
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "health": overall_health
        }
    
    except Exception as e:
        logger.error(f"Failed to get health status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get health status: {e}")

@router.get("/health/detailed")
async def get_detailed_health_status(
    health_checker: HealthChecker = Depends(get_health_checker_dep)
):
    """Get detailed health status for all checks"""
    try:
        # Run all health checks
        health_results = await health_checker.run_all_health_checks()
        overall_health = health_checker.get_overall_health()
        
        # Format results
        detailed_results = {}
        for check_name, result in health_results.items():
            detailed_results[check_name] = {
                "status": result.status.value,
                "message": result.message,
                "response_time_ms": round(result.response_time_ms, 2),
                "timestamp": result.timestamp.isoformat(),
                "details": result.details
            }
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "overall": overall_health,
            "checks": detailed_results
        }
    
    except Exception as e:
        logger.error(f"Failed to get detailed health status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get detailed health status: {e}")

@router.get("/health/{check_name}")
async def get_specific_health_check(
    check_name: str,
    health_checker: HealthChecker = Depends(get_health_checker_dep)
):
    """Get specific health check result"""
    try:
        result = await health_checker.run_health_check(check_name)
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "check": {
                "name": result.name,
                "status": result.status.value,
                "message": result.message,
                "response_time_ms": round(result.response_time_ms, 2),
                "timestamp": result.timestamp.isoformat(),
                "details": result.details
            }
        }
    
    except Exception as e:
        logger.error(f"Failed to get health check {check_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get health check: {e}")

@router.get("/metrics")
async def get_all_metrics(
    format: str = Query(default="json", description="Output format (json)"),
    metrics: MetricsCollector = Depends(get_metrics_collector_dep)
):
    """Get all metrics"""
    try:
        metrics_data = metrics.export_metrics(format)
        
        if format.lower() == "json":
            import json
            return {
                "status": "success",
                "timestamp": datetime.now().isoformat(),
                "metrics": json.loads(metrics_data)
            }
        else:
            return {
                "status": "success",
                "timestamp": datetime.now().isoformat(),
                "metrics": metrics_data
            }
    
    except Exception as e:
        logger.error(f"Failed to get metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get metrics: {e}")

@router.get("/metrics/system")
async def get_system_metrics(
    metrics: MetricsCollector = Depends(get_metrics_collector_dep)
):
    """Get system resource metrics"""
    try:
        system_status = metrics.get_system_status()
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "system_metrics": system_status
        }
    
    except Exception as e:
        logger.error(f"Failed to get system metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get system metrics: {e}")

@router.get("/metrics/api")
async def get_api_metrics(
    metrics: MetricsCollector = Depends(get_metrics_collector_dep)
):
    """Get API performance metrics"""
    try:
        api_metrics = metrics.get_api_metrics()
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "api_metrics": api_metrics
        }
    
    except Exception as e:
        logger.error(f"Failed to get API metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get API metrics: {e}")

@router.get("/metrics/{metric_name}")
async def get_specific_metric(
    metric_name: str,
    minutes: int = Query(default=60, description="Time window in minutes"),
    metrics: MetricsCollector = Depends(get_metrics_collector_dep)
):
    """Get specific metric history"""
    try:
        # Get current value
        current_value = metrics.get_metric_value(metric_name)
        
        # Get history
        history = metrics.get_metric_history(metric_name, minutes)
        
        # Get histogram stats if applicable
        histogram_stats = metrics.get_histogram_stats(metric_name)
        
        # Format history
        history_data = []
        for metric in history:
            history_data.append({
                "value": metric.value,
                "timestamp": metric.timestamp.isoformat(),
                "labels": metric.labels
            })
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "metric": {
                "name": metric_name,
                "current_value": current_value,
                "history": history_data,
                "histogram_stats": histogram_stats if histogram_stats else None,
                "time_window_minutes": minutes
            }
        }
    
    except Exception as e:
        logger.error(f"Failed to get metric {metric_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get metric: {e}")

@router.get("/alerts")
async def get_alerts_status(
    metrics: MetricsCollector = Depends(get_metrics_collector_dep)
):
    """Get alerts status"""
    try:
        alerts_status = metrics.get_alerts_status()
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "alerts": alerts_status
        }
    
    except Exception as e:
        logger.error(f"Failed to get alerts status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get alerts status: {e}")

@router.get("/alerts/definitions")
async def get_alert_definitions(
    metrics: MetricsCollector = Depends(get_metrics_collector_dep)
):
    """Get all alert definitions"""
    try:
        alert_definitions = {}
        
        for alert_name, alert in metrics.alerts.items():
            alert_definitions[alert_name] = {
                "name": alert.name,
                "condition": alert.condition,
                "threshold": alert.threshold,
                "level": alert.level.value,
                "message": alert.message,
                "enabled": alert.enabled,
                "cooldown_minutes": alert.cooldown_minutes,
                "trigger_count": alert.trigger_count,
                "last_triggered": alert.last_triggered.isoformat() if alert.last_triggered else None
            }
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "alert_definitions": alert_definitions
        }
    
    except Exception as e:
        logger.error(f"Failed to get alert definitions: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get alert definitions: {e}")

@router.get("/business-metrics")
async def get_business_metrics(
    metrics: MetricsCollector = Depends(get_metrics_collector_dep)
):
    """Get business-specific metrics"""
    try:
        business_metrics = {
            "trading": {
                "total_trades": metrics.get_metric_value("trades_executed_total") or 0,
                "trading_signals": metrics.get_metric_value("trading_signals_total") or 0,
                "daily_pnl": metrics.get_metric_value("daily_pnl") or 0,
                "daily_pnl_percent": metrics.get_metric_value("daily_pnl_percent") or 0,
                "portfolio_value": metrics.get_metric_value("portfolio_total_value") or 0,
                "unrealized_pnl": metrics.get_metric_value("portfolio_unrealized_pnl") or 0,
                "realized_pnl": metrics.get_metric_value("portfolio_realized_pnl") or 0
            },
            "ml_models": {
                "total_predictions": metrics.get_metric_value("ml_predictions_total") or 0,
                "low_confidence_predictions": metrics.get_metric_value("ml_low_confidence_predictions") or 0,
                "model_accuracy": metrics.get_metric_value("ml_model_accuracy") or 0,
                "feature_computations": metrics.get_metric_value("feature_computations_total") or 0,
                "avg_prediction_confidence": None,
                "avg_prediction_time": None
            },
            "configuration": {
                "config_changes": metrics.get_metric_value("config_changes_total") or 0,
                "profile_switches": metrics.get_metric_value("profile_switches_total") or 0
            }
        }
        
        # Get average confidence and prediction time
        confidence_stats = metrics.get_histogram_stats("ml_prediction_confidence")
        if confidence_stats:
            business_metrics["ml_models"]["avg_prediction_confidence"] = confidence_stats.get("avg")
        
        prediction_time_stats = metrics.get_histogram_stats("ml_prediction_time_duration_ms")
        if prediction_time_stats:
            business_metrics["ml_models"]["avg_prediction_time"] = prediction_time_stats.get("avg")
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "business_metrics": business_metrics
        }
    
    except Exception as e:
        logger.error(f"Failed to get business metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get business metrics: {e}")

@router.get("/performance")
async def get_performance_overview(
    minutes: int = Query(default=60, description="Time window in minutes"),
    metrics: MetricsCollector = Depends(get_metrics_collector_dep),
    health_checker: HealthChecker = Depends(get_health_checker_dep)
):
    """Get comprehensive performance overview"""
    try:
        # Get system metrics
        system_metrics = metrics.get_system_status()
        
        # Get API metrics
        api_metrics = metrics.get_api_metrics()
        
        # Get health status
        overall_health = health_checker.get_overall_health()
        
        # Get business metrics
        trading_metrics = {
            "daily_pnl_percent": metrics.get_metric_value("daily_pnl_percent") or 0,
            "total_trades": metrics.get_metric_value("trades_executed_total") or 0,
            "model_accuracy": metrics.get_metric_value("ml_model_accuracy") or 0
        }
        
        # Calculate performance score (0-100)
        performance_score = 100
        
        # Deduct points for issues
        if overall_health["status"] == HealthStatus.UNHEALTHY:
            performance_score -= 30
        elif overall_health["status"] == HealthStatus.DEGRADED:
            performance_score -= 15
        
        if system_metrics.get("cpu_usage_percent", 0) > 80:
            performance_score -= 10
        
        if system_metrics.get("memory_usage_percent", 0) > 85:
            performance_score -= 10
        
        if api_metrics.get("error_rate", 0) > 5:
            performance_score -= 15
        
        avg_response_time = api_metrics.get("response_times", {}).get("avg", 0)
        if avg_response_time > 1000:
            performance_score -= 10
        
        performance_score = max(0, performance_score)  # Ensure not negative
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "performance_overview": {
                "performance_score": performance_score,
                "health_status": overall_health["status"],
                "system_metrics": system_metrics,
                "api_metrics": api_metrics,
                "business_metrics": trading_metrics,
                "time_window_minutes": minutes
            }
        }
    
    except Exception as e:
        logger.error(f"Failed to get performance overview: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get performance overview: {e}")

@router.post("/start-monitoring")
async def start_monitoring(
    metrics: MetricsCollector = Depends(get_metrics_collector_dep)
):
    """Start background monitoring"""
    try:
        await metrics.start_background_collection()
        
        return {
            "status": "success",
            "message": "Background monitoring started",
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error(f"Failed to start monitoring: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to start monitoring: {e}")

@router.post("/stop-monitoring")
async def stop_monitoring(
    metrics: MetricsCollector = Depends(get_metrics_collector_dep)
):
    """Stop background monitoring"""
    try:
        await metrics.stop_background_collection()
        
        return {
            "status": "success",
            "message": "Background monitoring stopped",
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error(f"Failed to stop monitoring: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to stop monitoring: {e}")

@router.get("/uptime")
async def get_uptime(
    metrics: MetricsCollector = Depends(get_metrics_collector_dep)
):
    """Get system uptime information"""
    try:
        uptime_seconds = metrics.get_metric_value("uptime_seconds") or 0
        uptime_hours = uptime_seconds / 3600
        uptime_days = uptime_hours / 24
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "uptime": {
                "seconds": uptime_seconds,
                "hours": round(uptime_hours, 2),
                "days": round(uptime_days, 2),
                "human_readable": f"{int(uptime_days)}d {int(uptime_hours % 24)}h {int((uptime_seconds % 3600) / 60)}m"
            }
        }
    
    except Exception as e:
        logger.error(f"Failed to get uptime: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get uptime: {e}")

@router.get("/status")
async def get_monitoring_status():
    """Get monitoring system status"""
    try:
        metrics = get_metrics_collector()
        health_checker = get_health_checker()
        
        # Check if background collection is running
        background_running = (
            metrics._system_metrics_task is not None and 
            not metrics._system_metrics_task.done()
        )
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "monitoring_status": {
                "metrics_collector_active": True,
                "health_checker_active": True,
                "background_collection_running": background_running,
                "total_metrics": len(metrics.metrics),
                "total_alerts": len(metrics.alerts),
                "last_health_check": max(
                    (r.timestamp for r in health_checker.last_results.values()),
                    default=datetime.min
                ).isoformat() if health_checker.last_results else None
            }
        }
    
    except Exception as e:
        logger.error(f"Failed to get monitoring status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get monitoring status: {e}")
