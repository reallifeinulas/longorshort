#!/usr/bin/env python3
"""
Performance Monitoring Middleware
FastAPI middleware for automatic metrics collection
"""

import time
import asyncio
from typing import Callable, Dict, Any
from fastapi import Request, Response
from fastapi.responses import JSONResponse
import logging

from app.monitoring.metrics_collector import get_metrics_collector, MetricType

logger = logging.getLogger("longorshort.monitoring.middleware")

class PerformanceMonitoringMiddleware:
    """FastAPI middleware for performance monitoring"""
    
    def __init__(self, app: Callable):
        self.app = app
        self.metrics = get_metrics_collector()
    
    async def __call__(self, scope: Dict[str, Any], receive: Callable, send: Callable):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        # Extract request info
        request = Request(scope, receive)
        method = request.method
        path = request.url.path
        
        # Start timing
        start_time = time.time()
        
        # Track request
        self.metrics.increment_counter(
            "api_requests_total", 
            labels={"method": method, "path": path}
        )
        
        # Response capture
        status_code = 200
        response_body = b""
        
        async def send_wrapper(message):
            nonlocal status_code, response_body
            
            if message["type"] == "http.response.start":
                status_code = message["status"]
            elif message["type"] == "http.response.body":
                response_body += message.get("body", b"")
            
            await send(message)
        
        try:
            # Process request
            await self.app(scope, receive, send_wrapper)
            
        except Exception as e:
            logger.error(f"❌ Request error: {e}")
            status_code = 500
            
            # Track error
            self.metrics.increment_counter(
                "api_errors_total",
                labels={"method": method, "path": path, "error_type": type(e).__name__}
            )
            
            # Send error response
            error_response = JSONResponse(
                status_code=500,
                content={"error": "Internal server error", "detail": str(e)}
            )
            await error_response(scope, receive, send)
        
        finally:
            # Calculate metrics
            duration_ms = (time.time() - start_time) * 1000
            
            # Record timing
            self.metrics.record_timing(
                "api_response_time",
                duration_ms,
                labels={"method": method, "path": path, "status": str(status_code)}
            )
            
            # Record status code
            self.metrics.increment_counter(
                f"api_responses_{status_code}",
                labels={"method": method, "path": path}
            )
            
            # Track response size
            if response_body:
                self.metrics.record_histogram(
                    "api_response_size_bytes",
                    len(response_body),
                    labels={"method": method, "path": path}
                )
            
            # Log slow requests
            if duration_ms > 1000:  # > 1 second
                logger.warning(f"🐌 Slow request: {method} {path} took {duration_ms:.2f}ms")

class DatabaseMonitoringMixin:
    """Mixin for database operation monitoring"""
    
    def __init__(self):
        self.metrics = get_metrics_collector()
    
    async def track_query(self, operation: str, table: str = None):
        """Context manager for tracking database queries"""
        return DatabaseQueryTracker(self.metrics, operation, table)

class DatabaseQueryTracker:
    """Context manager for database query tracking"""
    
    def __init__(self, metrics, operation: str, table: str = None):
        self.metrics = metrics
        self.operation = operation
        self.table = table
        self.start_time = None
    
    async def __aenter__(self):
        self.start_time = time.time()
        self.metrics.increment_counter(
            "database_queries_total",
            labels={"operation": self.operation, "table": self.table or "unknown"}
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration_ms = (time.time() - self.start_time) * 1000
            
            labels = {"operation": self.operation, "table": self.table or "unknown"}
            
            if exc_type is None:
                # Success
                self.metrics.record_timing("database_query_duration", duration_ms, labels)
            else:
                # Error
                self.metrics.increment_counter(
                    "database_errors_total",
                    labels={**labels, "error_type": exc_type.__name__}
                )
                logger.error(f"❌ Database error in {self.operation}: {exc_val}")

class ModelMonitoringMixin:
    """Mixin for ML model monitoring"""
    
    def __init__(self):
        self.metrics = get_metrics_collector()
    
    def track_prediction(self, model_name: str, confidence: float, prediction_time_ms: float):
        """Track ML model prediction"""
        # Track prediction count
        self.metrics.increment_counter(
            "ml_predictions_total",
            labels={"model": model_name}
        )
        
        # Track confidence
        self.metrics.record_histogram(
            "ml_prediction_confidence",
            confidence,
            labels={"model": model_name}
        )
        
        # Track prediction time
        self.metrics.record_timing(
            "ml_prediction_time",
            prediction_time_ms,
            labels={"model": model_name}
        )
        
        # Alert on low confidence
        if confidence < 0.6:
            self.metrics.increment_counter(
                "ml_low_confidence_predictions",
                labels={"model": model_name}
            )
    
    def track_model_accuracy(self, model_name: str, accuracy: float):
        """Track model accuracy metrics"""
        self.metrics.set_gauge(
            "ml_model_accuracy",
            accuracy,
            labels={"model": model_name}
        )
    
    def track_feature_computation(self, symbol: str, feature_count: int, computation_time_ms: float):
        """Track feature computation metrics"""
        self.metrics.increment_counter(
            "feature_computations_total",
            labels={"symbol": symbol}
        )
        
        self.metrics.set_gauge(
            "feature_count",
            feature_count,
            labels={"symbol": symbol}
        )
        
        self.metrics.record_timing(
            "feature_computation_time",
            computation_time_ms,
            labels={"symbol": symbol}
        )

class TradingMonitoringMixin:
    """Mixin for trading operation monitoring"""
    
    def __init__(self):
        self.metrics = get_metrics_collector()
    
    def track_trade_signal(self, symbol: str, signal: str, confidence: float):
        """Track trading signal generation"""
        self.metrics.increment_counter(
            "trading_signals_total",
            labels={"symbol": symbol, "signal": signal}
        )
        
        self.metrics.record_histogram(
            "trading_signal_confidence",
            confidence,
            labels={"symbol": symbol, "signal": signal}
        )
    
    def track_trade_execution(self, symbol: str, side: str, amount: float, price: float):
        """Track trade execution"""
        self.metrics.increment_counter(
            "trades_executed_total",
            labels={"symbol": symbol, "side": side}
        )
        
        self.metrics.record_histogram(
            "trade_amount",
            amount,
            labels={"symbol": symbol, "side": side}
        )
        
        self.metrics.record_histogram(
            "trade_price",
            price,
            labels={"symbol": symbol, "side": side}
        )
    
    def track_portfolio_value(self, total_value: float, unrealized_pnl: float, realized_pnl: float):
        """Track portfolio metrics"""
        self.metrics.set_gauge("portfolio_total_value", total_value)
        self.metrics.set_gauge("portfolio_unrealized_pnl", unrealized_pnl)
        self.metrics.set_gauge("portfolio_realized_pnl", realized_pnl)
    
    def track_daily_pnl(self, daily_pnl: float, daily_pnl_percent: float):
        """Track daily P&L"""
        self.metrics.set_gauge("daily_pnl", daily_pnl)
        self.metrics.set_gauge("daily_pnl_percent", daily_pnl_percent)
        
        # Alert on high loss
        if daily_pnl_percent < -0.05:  # -5%
            self.metrics.increment_counter("high_daily_loss_alerts")

class ConfigurationMonitoringMixin:
    """Mixin for configuration change monitoring"""
    
    def __init__(self):
        self.metrics = get_metrics_collector()
    
    def track_config_change(self, key: str, old_value: Any, new_value: Any):
        """Track configuration changes"""
        self.metrics.increment_counter(
            "config_changes_total",
            labels={"key": key}
        )
        
        logger.info(f"📊 Config changed: {key} = {old_value} → {new_value}")
    
    def track_profile_switch(self, profile_type: str, old_profile: str, new_profile: str):
        """Track profile switches"""
        self.metrics.increment_counter(
            "profile_switches_total",
            labels={"type": profile_type, "from": old_profile, "to": new_profile}
        )

# Decorator for automatic function timing
def monitor_performance(metric_name: str = None, labels: Dict[str, str] = None):
    """Decorator for monitoring function performance"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            name = metric_name or f"{func.__module__}.{func.__name__}"
            
            start_time = time.time()
            metrics = get_metrics_collector()
            
            try:
                result = await func(*args, **kwargs)
                
                duration_ms = (time.time() - start_time) * 1000
                metrics.record_timing(name, duration_ms, labels)
                
                return result
                
            except Exception as e:
                metrics.increment_counter(
                    f"{name}_errors",
                    labels={**(labels or {}), "error_type": type(e).__name__}
                )
                raise
        
        def sync_wrapper(*args, **kwargs):
            name = metric_name or f"{func.__module__}.{func.__name__}"
            
            start_time = time.time()
            metrics = get_metrics_collector()
            
            try:
                result = func(*args, **kwargs)
                
                duration_ms = (time.time() - start_time) * 1000
                metrics.record_timing(name, duration_ms, labels)
                
                return result
                
            except Exception as e:
                metrics.increment_counter(
                    f"{name}_errors",
                    labels={**(labels or {}), "error_type": type(e).__name__}
                )
                raise
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator
