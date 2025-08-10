"""
Logging Configuration
Structured logging setup for the application
"""

import logging
import logging.config
import sys
from datetime import datetime
from typing import Optional

def setup_logger(log_level: str = "INFO", log_file: Optional[str] = None):
    """
    Setup structured logging for the application
    """
    
    # Custom formatter for structured logs
    class StructuredFormatter(logging.Formatter):
        def format(self, record):
            # Add timestamp
            record.timestamp = datetime.utcnow().isoformat()
            
            # Add service name
            record.service = "longorshort"
            
            # Format the message
            formatted = super().format(record)
            return formatted
    
    # Logging configuration
    config = {
        'version': 1,
        'disable_existing_loggers': False,
        'formatters': {
            'structured': {
                '()': StructuredFormatter,
                'format': '[{timestamp}] {levelname:8} | {service:12} | {name:25} | {message}',
                'style': '{'
            },
            'simple': {
                'format': '[{asctime}] {levelname:8} | {name:25} | {message}',
                'style': '{'
            }
        },
        'handlers': {
            'console': {
                'class': 'logging.StreamHandler',
                'level': log_level,
                'formatter': 'structured',
                'stream': sys.stdout
            }
        },
        'root': {
            'level': log_level,
            'handlers': ['console']
        },
        'loggers': {
            'longorshort': {
                'level': log_level,
                'handlers': ['console'],
                'propagate': False
            },
            'uvicorn': {
                'level': 'INFO',
                'handlers': ['console'],
                'propagate': False
            },
            'uvicorn.error': {
                'level': 'INFO',
                'handlers': ['console'],
                'propagate': False
            },
            'uvicorn.access': {
                'level': 'INFO',
                'handlers': ['console'],
                'propagate': False
            }
        }
    }
    
    # Add file handler if log_file is specified
    if log_file:
        config['handlers']['file'] = {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': log_level,
            'formatter': 'structured',
            'filename': log_file,
            'maxBytes': 10 * 1024 * 1024,  # 10MB
            'backupCount': 5
        }
        
        # Add file handler to all loggers
        for logger_name in config['loggers']:
            config['loggers'][logger_name]['handlers'].append('file')
        
        config['root']['handlers'].append('file')
    
    # Apply configuration
    logging.config.dictConfig(config)
    
    # Set up third-party loggers
    logging.getLogger('websockets').setLevel(logging.WARNING)
    logging.getLogger('asyncpg').setLevel(logging.WARNING)
    logging.getLogger('ccxt').setLevel(logging.WARNING)
    
    logger = logging.getLogger("longorshort.setup")
    logger.info("🔧 Logging configured successfully")
    
    if log_file:
        logger.info(f"📁 Log file: {log_file}")

def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance with the given name
    """
    return logging.getLogger(f"longorshort.{name}")

# Trading-specific log functions
class TradingLogger:
    """
    Specialized logger for trading events
    """
    
    def __init__(self):
        self.logger = get_logger("trading")
    
    def log_trade(self, action: str, symbol: str, quantity: float, 
                  price: float, confidence: float = None, reason: str = None):
        """Log a trade execution"""
        extra_info = f"confidence={confidence}" if confidence else ""
        if reason:
            extra_info += f" reason='{reason}'"
        
        self.logger.info(
            f"TRADE {action} {symbol} qty={quantity} price={price} {extra_info}"
        )
    
    def log_signal(self, symbol: str, signal: str, confidence: float, 
                   features: dict = None):
        """Log a trading signal"""
        self.logger.info(
            f"SIGNAL {symbol} {signal} confidence={confidence:.3f}"
        )
    
    def log_position_update(self, symbol: str, old_qty: float, new_qty: float, 
                          pnl: float):
        """Log position updates"""
        self.logger.info(
            f"POSITION {symbol} qty={old_qty:.6f}->{new_qty:.6f} pnl={pnl:.2f}"
        )
    
    def log_risk_event(self, event_type: str, symbol: str, details: str):
        """Log risk management events"""
        self.logger.warning(
            f"RISK {event_type} {symbol} {details}"
        )
    
    def log_error(self, operation: str, symbol: str, error: str):
        """Log trading errors"""
        self.logger.error(
            f"ERROR {operation} {symbol} {error}"
        )

# Market data logger
class MarketDataLogger:
    """
    Specialized logger for market data events
    """
    
    def __init__(self):
        self.logger = get_logger("market_data")
    
    def log_data_received(self, symbol: str, source: str, latency_ms: float = None):
        """Log market data reception"""
        latency_info = f"latency={latency_ms:.1f}ms" if latency_ms else ""
        self.logger.debug(f"DATA {symbol} from {source} {latency_info}")
    
    def log_data_quality_issue(self, symbol: str, issue: str):
        """Log data quality issues"""
        self.logger.warning(f"DATA_QUALITY {symbol} {issue}")
    
    def log_connection_event(self, symbol: str, event: str, details: str = ""):
        """Log connection events"""
        self.logger.info(f"CONNECTION {symbol} {event} {details}")

# Performance logger
class PerformanceLogger:
    """
    Logger for performance metrics
    """
    
    def __init__(self):
        self.logger = get_logger("performance")
    
    def log_execution_time(self, operation: str, duration_ms: float, 
                          details: str = ""):
        """Log operation execution time"""
        self.logger.info(f"PERF {operation} {duration_ms:.2f}ms {details}")
    
    def log_throughput(self, operation: str, count: int, duration_s: float):
        """Log throughput metrics"""
        throughput = count / duration_s if duration_s > 0 else 0
        self.logger.info(f"THROUGHPUT {operation} {throughput:.1f}/s ({count} in {duration_s:.1f}s)")
    
    def log_resource_usage(self, cpu_percent: float, memory_mb: float, 
                          connections: int = None):
        """Log resource usage"""
        conn_info = f"conn={connections}" if connections else ""
        self.logger.info(f"RESOURCES cpu={cpu_percent:.1f}% mem={memory_mb:.1f}MB {conn_info}")

# Global logger instances
trading_logger = TradingLogger()
market_data_logger = MarketDataLogger()
performance_logger = PerformanceLogger()
