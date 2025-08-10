#!/usr/bin/env python3
"""
Exchange Service - Real Market Data Integration
CCXT-based multi-exchange support with real-time data
"""

import ccxt
import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import json

from app.config.settings import get_settings
from app.monitoring.middleware import DatabaseMonitoringMixin

logger = logging.getLogger("longorshort.exchange")

class ExchangeType(str, Enum):
    """Supported exchanges"""
    BINANCE = "binance"
    COINBASE = "coinbase"
    KRAKEN = "kraken"

class OrderSide(str, Enum):
    """Order side"""
    BUY = "buy"
    SELL = "sell"

class OrderType(str, Enum):
    """Order type"""
    MARKET = "market"
    LIMIT = "limit"

@dataclass
class TickerData:
    """Real-time ticker data"""
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    bid: Optional[float] = None
    ask: Optional[float] = None
    change: Optional[float] = None
    change_percent: Optional[float] = None

@dataclass
class OHLCVData:
    """OHLCV candlestick data"""
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    timeframe: str

class ExchangeService(DatabaseMonitoringMixin):
    """Multi-exchange service for real market data"""
    
    def __init__(self):
        super().__init__()
        self.settings = get_settings()
        self.exchanges: Dict[str, ccxt.Exchange] = {}
        self.primary_exchange = ExchangeType.BINANCE
        self.backup_exchange = ExchangeType.COINBASE
        self.connected = False
        
        # Rate limiting
        self.rate_limits = {
            ExchangeType.BINANCE: {"requests": 1200, "window": 60},  # 1200 req/min
            ExchangeType.COINBASE: {"requests": 100, "window": 60},   # 100 req/min
        }
        
        self.last_requests = {}
        
    async def initialize(self):
        """Initialize exchange connections"""
        try:
            logger.info("🔄 Initializing exchange connections...")
            
            # Initialize Binance
            await self._init_binance()
            
            # Initialize Coinbase Pro
            await self._init_coinbase()
            
            # Test connections
            await self._test_connections()
            
            self.connected = True
            logger.info("✅ Exchange service initialized successfully")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize exchange service: {e}")
            raise
    
    async def _init_binance(self):
        """Initialize Binance exchange"""
        try:
            config = {
                'apiKey': self.settings.exchange.binance_api_key,
                'secret': self.settings.exchange.binance_secret_key,
                'sandbox': self.settings.exchange.binance_testnet,
                'enableRateLimit': True,
                'options': {
                    'defaultType': 'spot',  # spot, future, margin
                }
            }
            
            # Remove None values
            config = {k: v for k, v in config.items() if v is not None}
            
            self.exchanges[ExchangeType.BINANCE] = ccxt.binance(config)
            
            logger.info(f"✅ Binance initialized (sandbox: {self.settings.exchange.binance_testnet})")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize Binance: {e}")
            # Continue without Binance if it fails
    
    async def _init_coinbase(self):
        """Initialize Coinbase Pro exchange"""
        try:
            config = {
                'apiKey': self.settings.exchange.coinbase_api_key,
                'secret': self.settings.exchange.coinbase_secret_key,
                'passphrase': self.settings.exchange.coinbase_passphrase,
                'sandbox': self.settings.exchange.coinbase_sandbox,
                'enableRateLimit': True,
            }
            
            # Remove None values
            config = {k: v for k, v in config.items() if v is not None}
            
            if len(config) > 2:  # More than just sandbox and enableRateLimit
                self.exchanges[ExchangeType.COINBASE] = ccxt.coinbasepro(config)
                logger.info(f"✅ Coinbase Pro initialized (sandbox: {self.settings.exchange.coinbase_sandbox})")
            else:
                logger.warning("⚠️ Coinbase Pro credentials not provided, skipping")
                
        except Exception as e:
            logger.error(f"❌ Failed to initialize Coinbase Pro: {e}")
            # Continue without Coinbase if it fails
    
    async def _test_connections(self):
        """Test exchange connections"""
        for name, exchange in self.exchanges.items():
            try:
                # Test basic connectivity
                await asyncio.get_event_loop().run_in_executor(
                    None, exchange.load_markets
                )
                logger.info(f"✅ {name} connection test successful")
                
            except Exception as e:
                logger.warning(f"⚠️ {name} connection test failed: {e}")
    
    def _get_primary_exchange(self) -> Optional[ccxt.Exchange]:
        """Get primary exchange instance"""
        return self.exchanges.get(self.primary_exchange)
    
    def _get_backup_exchange(self) -> Optional[ccxt.Exchange]:
        """Get backup exchange instance"""
        return self.exchanges.get(self.backup_exchange)
    
    async def _rate_limit_check(self, exchange_type: ExchangeType) -> bool:
        """Check if we're within rate limits"""
        if exchange_type not in self.rate_limits:
            return True
        
        now = datetime.now()
        key = f"{exchange_type}_requests"
        
        if key not in self.last_requests:
            self.last_requests[key] = []
        
        # Remove old requests outside the window
        window = self.rate_limits[exchange_type]["window"]
        cutoff = now - timedelta(seconds=window)
        self.last_requests[key] = [
            req_time for req_time in self.last_requests[key] 
            if req_time > cutoff
        ]
        
        # Check if we're under the limit
        max_requests = self.rate_limits[exchange_type]["requests"]
        if len(self.last_requests[key]) >= max_requests:
            logger.warning(f"⚠️ Rate limit reached for {exchange_type}")
            return False
        
        # Add current request
        self.last_requests[key].append(now)
        return True
    
    async def get_ticker(self, symbol: str, exchange_type: Optional[ExchangeType] = None) -> Optional[TickerData]:
        """Get real-time ticker data"""
        try:
            # Choose exchange
            if exchange_type:
                exchange = self.exchanges.get(exchange_type)
            else:
                exchange = self._get_primary_exchange()
                if not exchange:
                    exchange = self._get_backup_exchange()
            
            if not exchange:
                logger.error("❌ No exchange available for ticker request")
                return None
            
            # Rate limit check
            exchange_name = exchange.id
            if not await self._rate_limit_check(ExchangeType(exchange_name)):
                await asyncio.sleep(1)  # Brief pause if rate limited
            
            # Fetch ticker
            ticker = await asyncio.get_event_loop().run_in_executor(
                None, exchange.fetch_ticker, symbol
            )
            
            # Convert to our format
            ticker_data = TickerData(
                symbol=symbol,
                timestamp=datetime.fromtimestamp(ticker['timestamp'] / 1000) if ticker['timestamp'] else datetime.now(),
                open=float(ticker['open']) if ticker['open'] else 0.0,
                high=float(ticker['high']) if ticker['high'] else 0.0,
                low=float(ticker['low']) if ticker['low'] else 0.0,
                close=float(ticker['close']) if ticker['close'] else 0.0,
                volume=float(ticker['baseVolume']) if ticker['baseVolume'] else 0.0,
                bid=float(ticker['bid']) if ticker['bid'] else None,
                ask=float(ticker['ask']) if ticker['ask'] else None,
                change=float(ticker['change']) if ticker['change'] else None,
                change_percent=float(ticker['percentage']) if ticker['percentage'] else None
            )
            
            logger.debug(f"📊 Ticker received: {symbol} = ${ticker_data.close:.2f}")
            return ticker_data
            
        except Exception as e:
            logger.error(f"❌ Failed to get ticker for {symbol}: {e}")
            return None
    
    async def get_historical_data(self, symbol: str, timeframe: str = '1h', 
                                 limit: int = 100, since: Optional[datetime] = None,
                                 exchange_type: Optional[ExchangeType] = None) -> List[OHLCVData]:
        """Get historical OHLCV data"""
        try:
            # Choose exchange
            if exchange_type:
                exchange = self.exchanges.get(exchange_type)
            else:
                exchange = self._get_primary_exchange()
                if not exchange:
                    exchange = self._get_backup_exchange()
            
            if not exchange:
                logger.error("❌ No exchange available for historical data request")
                return []
            
            # Rate limit check
            exchange_name = exchange.id
            if not await self._rate_limit_check(ExchangeType(exchange_name)):
                await asyncio.sleep(2)  # Longer pause for historical data
            
            # Convert since to timestamp
            since_timestamp = None
            if since:
                since_timestamp = int(since.timestamp() * 1000)
            
            # Fetch OHLCV data
            ohlcv = await asyncio.get_event_loop().run_in_executor(
                None, exchange.fetch_ohlcv, symbol, timeframe, since_timestamp, limit
            )
            
            # Convert to our format
            historical_data = []
            for candle in ohlcv:
                data = OHLCVData(
                    symbol=symbol,
                    timestamp=datetime.fromtimestamp(candle[0] / 1000),
                    open=float(candle[1]),
                    high=float(candle[2]),
                    low=float(candle[3]),
                    close=float(candle[4]),
                    volume=float(candle[5]),
                    timeframe=timeframe
                )
                historical_data.append(data)
            
            logger.info(f"📈 Historical data received: {symbol} ({len(historical_data)} candles)")
            return historical_data
            
        except Exception as e:
            logger.error(f"❌ Failed to get historical data for {symbol}: {e}")
            return []
    
    async def get_multiple_tickers(self, symbols: List[str], 
                                  exchange_type: Optional[ExchangeType] = None) -> Dict[str, TickerData]:
        """Get multiple tickers efficiently"""
        try:
            # Choose exchange
            if exchange_type:
                exchange = self.exchanges.get(exchange_type)
            else:
                exchange = self._get_primary_exchange()
                if not exchange:
                    exchange = self._get_backup_exchange()
            
            if not exchange:
                logger.error("❌ No exchange available for multiple tickers request")
                return {}
            
            # Rate limit check
            exchange_name = exchange.id
            if not await self._rate_limit_check(ExchangeType(exchange_name)):
                await asyncio.sleep(1)
            
            # Fetch all tickers
            tickers = await asyncio.get_event_loop().run_in_executor(
                None, exchange.fetch_tickers, symbols
            )
            
            # Convert to our format
            result = {}
            for symbol, ticker in tickers.items():
                if symbol in symbols:
                    ticker_data = TickerData(
                        symbol=symbol,
                        timestamp=datetime.fromtimestamp(ticker['timestamp'] / 1000) if ticker['timestamp'] else datetime.now(),
                        open=float(ticker['open']) if ticker['open'] else 0.0,
                        high=float(ticker['high']) if ticker['high'] else 0.0,
                        low=float(ticker['low']) if ticker['low'] else 0.0,
                        close=float(ticker['close']) if ticker['close'] else 0.0,
                        volume=float(ticker['baseVolume']) if ticker['baseVolume'] else 0.0,
                        bid=float(ticker['bid']) if ticker['bid'] else None,
                        ask=float(ticker['ask']) if ticker['ask'] else None,
                        change=float(ticker['change']) if ticker['change'] else None,
                        change_percent=float(ticker['percentage']) if ticker['percentage'] else None
                    )
                    result[symbol] = ticker_data
            
            logger.info(f"📊 Multiple tickers received: {len(result)} symbols")
            return result
            
        except Exception as e:
            logger.error(f"❌ Failed to get multiple tickers: {e}")
            return {}
    
    async def get_available_symbols(self, exchange_type: Optional[ExchangeType] = None) -> List[str]:
        """Get available trading symbols"""
        try:
            # Choose exchange
            if exchange_type:
                exchange = self.exchanges.get(exchange_type)
            else:
                exchange = self._get_primary_exchange()
                if not exchange:
                    exchange = self._get_backup_exchange()
            
            if not exchange:
                logger.error("❌ No exchange available for symbols request")
                return []
            
            # Load markets
            markets = await asyncio.get_event_loop().run_in_executor(
                None, exchange.load_markets
            )
            
            # Filter for active spot markets
            symbols = []
            for symbol, market in markets.items():
                if market.get('active', True) and market.get('type') == 'spot':
                    symbols.append(symbol)
            
            logger.info(f"📋 Available symbols: {len(symbols)} found")
            return sorted(symbols)
            
        except Exception as e:
            logger.error(f"❌ Failed to get available symbols: {e}")
            return []
    
    async def get_exchange_info(self, exchange_type: Optional[ExchangeType] = None) -> Dict[str, Any]:
        """Get exchange information and status"""
        try:
            # Choose exchange
            if exchange_type:
                exchange = self.exchanges.get(exchange_type)
                name = exchange_type
            else:
                exchange = self._get_primary_exchange()
                name = self.primary_exchange
            
            if not exchange:
                return {"status": "disconnected", "exchange": name}
            
            # Get basic info
            info = {
                "exchange": name,
                "status": "connected",
                "id": exchange.id,
                "name": exchange.name,
                "has": {
                    "fetch_ticker": exchange.has.get('fetchTicker', False),
                    "fetch_tickers": exchange.has.get('fetchTickers', False),
                    "fetch_ohlcv": exchange.has.get('fetchOHLCV', False),
                    "fetch_order_book": exchange.has.get('fetchOrderBook', False),
                    "create_order": exchange.has.get('createOrder', False),
                    "websocket": exchange.has.get('ws', False),
                },
                "rate_limit": exchange.rateLimit,
                "timeframes": list(exchange.timeframes.keys()) if hasattr(exchange, 'timeframes') else [],
                "markets_count": len(exchange.markets) if hasattr(exchange, 'markets') else 0
            }
            
            return info
            
        except Exception as e:
            logger.error(f"❌ Failed to get exchange info: {e}")
            return {"status": "error", "error": str(e)}
    
    def is_connected(self) -> bool:
        """Check if exchange service is connected"""
        return self.connected and len(self.exchanges) > 0
    
    def get_connection_status(self) -> Dict[str, Any]:
        """Get detailed connection status"""
        status = {
            "connected": self.connected,
            "exchanges": {},
            "primary": self.primary_exchange,
            "backup": self.backup_exchange
        }
        
        for name, exchange in self.exchanges.items():
            status["exchanges"][name] = {
                "initialized": True,
                "id": exchange.id,
                "sandbox": getattr(exchange, 'sandbox', False),
                "rate_limit": exchange.rateLimit
            }
        
        return status
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform health check on exchange connections"""
        health = {
            "overall": "healthy",
            "exchanges": {},
            "timestamp": datetime.now().isoformat()
        }
        
        for name, exchange in self.exchanges.items():
            try:
                # Simple connectivity test
                start_time = datetime.now()
                await asyncio.get_event_loop().run_in_executor(
                    None, exchange.fetch_status
                )
                response_time = (datetime.now() - start_time).total_seconds() * 1000
                
                health["exchanges"][name] = {
                    "status": "healthy",
                    "response_time_ms": response_time,
                    "last_check": datetime.now().isoformat()
                }
                
            except Exception as e:
                health["exchanges"][name] = {
                    "status": "unhealthy",
                    "error": str(e),
                    "last_check": datetime.now().isoformat()
                }
                health["overall"] = "degraded"
        
        if not health["exchanges"]:
            health["overall"] = "unhealthy"
        
        return health
    
    async def close(self):
        """Close exchange connections"""
        try:
            for name, exchange in self.exchanges.items():
                if hasattr(exchange, 'close'):
                    await asyncio.get_event_loop().run_in_executor(
                        None, exchange.close
                    )
                logger.info(f"✅ Closed {name} connection")
            
            self.exchanges.clear()
            self.connected = False
            logger.info("✅ Exchange service closed")
            
        except Exception as e:
            logger.error(f"❌ Error closing exchange service: {e}")

# Global exchange service instance
_exchange_service: Optional[ExchangeService] = None

def get_exchange_service() -> ExchangeService:
    """Get global exchange service instance"""
    global _exchange_service
    if _exchange_service is None:
        _exchange_service = ExchangeService()
    return _exchange_service
