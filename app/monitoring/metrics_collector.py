#!/usr/bin/env python3
"""
Advanced Metrics Collection System
Production-ready monitoring with business and technical metrics
"""

import time
import psutil
import asyncio
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from collections import defaultdict, deque
import logging
import json
from enum import Enum

logger = logging.getLogger("longorshort.monitoring.metrics")

class MetricType(str, Enum):
    """Metric types"""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"

class AlertLevel(str, Enum):
    """Alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

@dataclass
class Metric:
    """Individual metric data point"""
    name: str
    value: float
    metric_type: MetricType
    labels: Dict[str, str] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    description: str = ""

@dataclass
class Alert:
    """Alert definition and state"""
    name: str
    condition: str
    threshold: float
    level: AlertLevel
    message: str
    enabled: bool = True
    last_triggered: Optional[datetime] = None
    trigger_count: int = 0
    cooldown_minutes: int = 5

class MetricsCollector:
    """Advanced metrics collection system"""
    
    def __init__(self, retention_hours: int = 24):
        self.metrics: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        self.counters: Dict[str, float] = defaultdict(float)
        self.gauges: Dict[str, float] = defaultdict(float)
        self.histograms: Dict[str, List[float]] = defaultdict(list)
        self.alerts: Dict[str, Alert] = {}
        self.alert_callbacks: List[Callable[[Alert, float], None]] = []
        
        self.retention_hours = retention_hours
        self.start_time = datetime.now()
        
        # Setup default alerts
        self._setup_default_alerts()
        
        # Start background tasks
        self._cleanup_task = None
        self._system_metrics_task = None
    
    def _setup_default_alerts(self):
        """Setup default system alerts"""
        
        # System resource alerts
        self.add_alert(Alert(
            name="high_cpu_usage",
            condition="cpu_usage_percent > threshold",
            threshold=80.0,
            level=AlertLevel.WARNING,
            message="High CPU usage detected: {value}%"
        ))
        
        self.add_alert(Alert(
            name="high_memory_usage", 
            condition="memory_usage_percent > threshold",
            threshold=85.0,
            level=AlertLevel.WARNING,
            message="High memory usage detected: {value}%"
        ))
        
        self.add_alert(Alert(
            name="low_disk_space",
            condition="disk_usage_percent > threshold",
            threshold=90.0,
            level=AlertLevel.ERROR,
            message="Low disk space: {value}% used"
        ))
        
        # API performance alerts
        self.add_alert(Alert(
            name="high_api_response_time",
            condition="api_response_time_avg > threshold",
            threshold=2000.0,  # 2 seconds
            level=AlertLevel.WARNING,
            message="High API response time: {value}ms"
        ))
        
        self.add_alert(Alert(
            name="high_error_rate",
            condition="api_error_rate > threshold",
            threshold=0.05,  # 5%
            level=AlertLevel.ERROR,
            message="High API error rate: {value}%"
        ))
        
        # Trading alerts
        self.add_alert(Alert(
            name="high_daily_loss",
            condition="daily_loss_percent > threshold",
            threshold=0.05,  # 5%
            level=AlertLevel.CRITICAL,
            message="High daily loss detected: {value}%"
        ))
        
        self.add_alert(Alert(
            name="low_model_confidence",
            condition="model_confidence_avg < threshold",
            threshold=0.6,
            level=AlertLevel.WARNING,
            message="Low model confidence: {value}"
        ))
    
    def record_metric(self, name: str, value: float, metric_type: MetricType, 
                     labels: Dict[str, str] = None, description: str = ""):
        """Record a metric"""
        metric = Metric(
            name=name,
            value=value,
            metric_type=metric_type,
            labels=labels or {},
            description=description
        )
        
        # Store in time series
        self.metrics[name].append(metric)
        
        # Update aggregated values
        if metric_type == MetricType.COUNTER:
            self.counters[name] += value
        elif metric_type == MetricType.GAUGE:
            self.gauges[name] = value
        elif metric_type == MetricType.HISTOGRAM:
            self.histograms[name].append(value)
            # Keep only recent values
            if len(self.histograms[name]) > 1000:
                self.histograms[name] = self.histograms[name][-1000:]
        
        # Check alerts
        self._check_alerts(name, value)
        
        logger.debug(f"📊 Recorded metric: {name} = {value} ({metric_type.value})")
    
    def increment_counter(self, name: str, value: float = 1.0, labels: Dict[str, str] = None):
        """Increment a counter metric"""
        self.record_metric(name, value, MetricType.COUNTER, labels)
    
    def set_gauge(self, name: str, value: float, labels: Dict[str, str] = None):
        """Set a gauge metric"""
        self.record_metric(name, value, MetricType.GAUGE, labels)
    
    def record_histogram(self, name: str, value: float, labels: Dict[str, str] = None):
        """Record a histogram value"""
        self.record_metric(name, value, MetricType.HISTOGRAM, labels)
    
    def record_timing(self, name: str, duration_ms: float, labels: Dict[str, str] = None):
        """Record timing metric in milliseconds"""
        self.record_histogram(f"{name}_duration_ms", duration_ms, labels)
    
    def get_metric_value(self, name: str) -> Optional[float]:
        """Get current value of a metric"""
        if name in self.gauges:
            return self.gauges[name]
        elif name in self.counters:
            return self.counters[name]
        elif name in self.histograms and self.histograms[name]:
            return sum(self.histograms[name]) / len(self.histograms[name])
        return None
    
    def get_metric_history(self, name: str, minutes: int = 60) -> List[Metric]:
        """Get metric history for specified time period"""
        if name not in self.metrics:
            return []
        
        cutoff_time = datetime.now() - timedelta(minutes=minutes)
        return [m for m in self.metrics[name] if m.timestamp >= cutoff_time]
    
    def get_histogram_stats(self, name: str) -> Dict[str, float]:
        """Get histogram statistics"""
        if name not in self.histograms or not self.histograms[name]:
            return {}
        
        values = sorted(self.histograms[name])
        count = len(values)
        
        return {
            "count": count,
            "min": values[0],
            "max": values[-1],
            "avg": sum(values) / count,
            "median": values[count // 2],
            "p95": values[int(count * 0.95)] if count > 20 else values[-1],
            "p99": values[int(count * 0.99)] if count > 100 else values[-1]
        }
    
    def add_alert(self, alert: Alert):
        """Add alert definition"""
        self.alerts[alert.name] = alert
        logger.info(f"✅ Added alert: {alert.name} ({alert.level.value})")
    
    def remove_alert(self, alert_name: str):
        """Remove alert definition"""
        if alert_name in self.alerts:
            del self.alerts[alert_name]
            logger.info(f"🗑️ Removed alert: {alert_name}")
    
    def add_alert_callback(self, callback: Callable[[Alert, float], None]):
        """Add alert callback function"""
        self.alert_callbacks.append(callback)
    
    def _check_alerts(self, metric_name: str, value: float):
        """Check if any alerts should be triggered"""
        for alert in self.alerts.values():
            if not alert.enabled:
                continue
            
            # Check cooldown
            if (alert.last_triggered and 
                datetime.now() - alert.last_triggered < timedelta(minutes=alert.cooldown_minutes)):
                continue
            
            # Simple condition evaluation
            should_trigger = False
            
            if alert.condition == f"{metric_name} > threshold":
                should_trigger = value > alert.threshold
            elif alert.condition == f"{metric_name} < threshold":
                should_trigger = value < alert.threshold
            elif alert.condition == f"{metric_name}_avg > threshold":
                # Check average of recent values
                recent_values = [m.value for m in self.get_metric_history(metric_name, 5)]
                if recent_values:
                    avg_value = sum(recent_values) / len(recent_values)
                    should_trigger = avg_value > alert.threshold
            
            if should_trigger:
                self._trigger_alert(alert, value)
    
    def _trigger_alert(self, alert: Alert, value: float):
        """Trigger an alert"""
        alert.last_triggered = datetime.now()
        alert.trigger_count += 1
        
        message = alert.message.format(value=value)
        logger.warning(f"🚨 Alert triggered: {alert.name} - {message}")
        
        # Call alert callbacks
        for callback in self.alert_callbacks:
            try:
                callback(alert, value)
            except Exception as e:
                logger.error(f"❌ Error in alert callback: {e}")
    
    async def collect_system_metrics(self):
        """Collect system resource metrics"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            self.set_gauge("cpu_usage_percent", cpu_percent)
            
            # Memory usage
            memory = psutil.virtual_memory()
            self.set_gauge("memory_usage_percent", memory.percent)
            self.set_gauge("memory_available_mb", memory.available / 1024 / 1024)
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            self.set_gauge("disk_usage_percent", disk_percent)
            self.set_gauge("disk_free_gb", disk.free / 1024 / 1024 / 1024)
            
            # Network I/O
            network = psutil.net_io_counters()
            self.increment_counter("network_bytes_sent", network.bytes_sent)
            self.increment_counter("network_bytes_recv", network.bytes_recv)
            
            # Process info
            process = psutil.Process()
            self.set_gauge("process_memory_mb", process.memory_info().rss / 1024 / 1024)
            self.set_gauge("process_cpu_percent", process.cpu_percent())
            
            # Uptime
            uptime_seconds = (datetime.now() - self.start_time).total_seconds()
            self.set_gauge("uptime_seconds", uptime_seconds)
            
        except Exception as e:
            logger.error(f"❌ Error collecting system metrics: {e}")
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status"""
        return {
            "cpu_usage_percent": self.get_metric_value("cpu_usage_percent"),
            "memory_usage_percent": self.get_metric_value("memory_usage_percent"),
            "memory_available_mb": self.get_metric_value("memory_available_mb"),
            "disk_usage_percent": self.get_metric_value("disk_usage_percent"),
            "disk_free_gb": self.get_metric_value("disk_free_gb"),
            "process_memory_mb": self.get_metric_value("process_memory_mb"),
            "process_cpu_percent": self.get_metric_value("process_cpu_percent"),
            "uptime_seconds": self.get_metric_value("uptime_seconds")
        }
    
    def get_api_metrics(self) -> Dict[str, Any]:
        """Get API performance metrics"""
        response_times = self.get_histogram_stats("api_response_time_duration_ms")
        
        return {
            "total_requests": self.get_metric_value("api_requests_total") or 0,
            "total_errors": self.get_metric_value("api_errors_total") or 0,
            "error_rate": self._calculate_error_rate(),
            "response_times": response_times
        }
    
    def _calculate_error_rate(self) -> float:
        """Calculate API error rate"""
        total_requests = self.get_metric_value("api_requests_total") or 0
        total_errors = self.get_metric_value("api_errors_total") or 0
        
        if total_requests == 0:
            return 0.0
        
        return (total_errors / total_requests) * 100
    
    def get_alerts_status(self) -> Dict[str, Any]:
        """Get alerts status"""
        active_alerts = []
        total_alerts = len(self.alerts)
        enabled_alerts = sum(1 for alert in self.alerts.values() if alert.enabled)
        
        for alert in self.alerts.values():
            if alert.last_triggered and alert.last_triggered > datetime.now() - timedelta(hours=1):
                active_alerts.append({
                    "name": alert.name,
                    "level": alert.level.value,
                    "last_triggered": alert.last_triggered.isoformat(),
                    "trigger_count": alert.trigger_count,
                    "message": alert.message
                })
        
        return {
            "total_alerts": total_alerts,
            "enabled_alerts": enabled_alerts,
            "active_alerts": active_alerts,
            "recent_alert_count": len(active_alerts)
        }
    
    def export_metrics(self, format: str = "json") -> str:
        """Export all metrics"""
        data = {
            "timestamp": datetime.now().isoformat(),
            "counters": dict(self.counters),
            "gauges": dict(self.gauges),
            "histograms": {name: self.get_histogram_stats(name) 
                          for name in self.histograms.keys()},
            "system_status": self.get_system_status(),
            "api_metrics": self.get_api_metrics(),
            "alerts_status": self.get_alerts_status()
        }
        
        if format.lower() == "json":
            return json.dumps(data, indent=2)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    async def start_background_collection(self):
        """Start background metric collection"""
        if self._system_metrics_task is None:
            self._system_metrics_task = asyncio.create_task(self._system_metrics_loop())
            logger.info("🔄 Started background system metrics collection")
        
        if self._cleanup_task is None:
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())
            logger.info("🔄 Started background metrics cleanup")
    
    async def stop_background_collection(self):
        """Stop background metric collection"""
        if self._system_metrics_task:
            self._system_metrics_task.cancel()
            self._system_metrics_task = None
        
        if self._cleanup_task:
            self._cleanup_task.cancel()
            self._cleanup_task = None
        
        logger.info("🛑 Stopped background metrics collection")
    
    async def _system_metrics_loop(self):
        """Background loop for system metrics collection"""
        while True:
            try:
                await self.collect_system_metrics()
                await asyncio.sleep(30)  # Collect every 30 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"❌ Error in system metrics loop: {e}")
                await asyncio.sleep(60)
    
    async def _cleanup_loop(self):
        """Background loop for metrics cleanup"""
        while True:
            try:
                await self._cleanup_old_metrics()
                await asyncio.sleep(3600)  # Cleanup every hour
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"❌ Error in cleanup loop: {e}")
                await asyncio.sleep(3600)
    
    async def _cleanup_old_metrics(self):
        """Clean up old metric data"""
        cutoff_time = datetime.now() - timedelta(hours=self.retention_hours)
        
        for name, metric_deque in self.metrics.items():
            # Remove old metrics
            while metric_deque and metric_deque[0].timestamp < cutoff_time:
                metric_deque.popleft()
        
        logger.debug("🧹 Cleaned up old metrics")

# Global metrics collector instance
_metrics_collector: Optional[MetricsCollector] = None

def get_metrics_collector() -> MetricsCollector:
    """Get global metrics collector instance"""
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
    return _metrics_collector

# Context manager for timing
class timer:
    """Context manager for measuring execution time"""
    
    def __init__(self, metric_name: str, labels: Dict[str, str] = None):
        self.metric_name = metric_name
        self.labels = labels or {}
        self.start_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration_ms = (time.time() - self.start_time) * 1000
            get_metrics_collector().record_timing(self.metric_name, duration_ms, self.labels)
