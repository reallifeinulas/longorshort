"""
Market Data Service
Real-time market data collection and distribution
"""

import asyncio
import json
import logging
import ccxt.async_support as ccxt
from datetime import datetime, timezone
from typing import Dict, List, Set, Optional, Any
import websockets
from websockets.exceptions import ConnectionClosed, WebSocketException

from app.database.connection import DatabaseManager
from app.services.websocket_manager import WebSocketManager
from app.config.settings import get_settings

logger = logging.getLogger("longorshort.market_data")

class MarketDataService:
    """
    Real-time market data collection and distribution service
    """
    
    def __init__(self, db_manager: DatabaseManager, websocket_manager: WebSocketManager):
        self.db = db_manager
        self.ws_manager = websocket_manager
        self.settings = get_settings()
        
        # Service state
        self.is_running = False
        self.subscribed_symbols: Set[str] = set()
        
        # Exchange connections
        self.exchanges = {}
        self.websocket_connections = {}
        
        # Data processing
        self.data_queue = asyncio.Queue()
        self.processing_tasks = []
        
        # Statistics
        self.stats = {
            "messages_received": 0,
            "messages_processed": 0,
            "errors": 0,
            "last_update": None,
            "active_symbols": 0
        }
        
        # Default symbols to monitor
        self.default_symbols = [
            "BTC/USDT", "ETH/USDT", "ADA/USDT", "DOT/USDT", "LINK/USDT"
        ]
    
    async def start(self):
        """
        Start the market data service
        """
        if self.is_running:
            logger.warning("⚠️ Market data service already running")
            return
        
        logger.info("🚀 Starting market data service...")
        
        try:
            # Initialize exchanges
            await self._initialize_exchanges()
            
            # Start data processing tasks
            await self._start_processing_tasks()
            
            # Subscribe to default symbols
            await self.subscribe_symbols(self.default_symbols)
            
            self.is_running = True
            logger.info("✅ Market data service started successfully")
            
        except Exception as e:
            logger.error(f"❌ Failed to start market data service: {e}")
            await self.stop()
            raise
    
    async def stop(self):
        """
        Stop the market data service
        """
        if not self.is_running:
            return
        
        logger.info("🛑 Stopping market data service...")
        
        self.is_running = False
        
        # Close WebSocket connections
        for symbol, ws in list(self.websocket_connections.items()):
            try:
                await ws.close()
            except:
                pass
        self.websocket_connections.clear()
        
        # Cancel processing tasks
        for task in self.processing_tasks:
            task.cancel()
        
        if self.processing_tasks:
            await asyncio.gather(*self.processing_tasks, return_exceptions=True)
        self.processing_tasks.clear()
        
        # Close exchanges
        for exchange in self.exchanges.values():
            try:
                await exchange.close()
            except:
                pass
        self.exchanges.clear()
        
        self.subscribed_symbols.clear()
        
        logger.info("✅ Market data service stopped")
    
    async def _initialize_exchanges(self):
        """
        Initialize exchange connections
        """
        try:
            # Initialize Binance
            self.exchanges['binance'] = ccxt.binance({
                'apiKey': self.settings.exchange.binance_api_key,
                'secret': self.settings.exchange.binance_secret_key,
                'sandbox': self.settings.exchange.binance_testnet,
                'enableRateLimit': True,
            })
            
            logger.info("✅ Binance exchange initialized")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize exchanges: {e}")
            raise
    
    async def _start_processing_tasks(self):
        """
        Start background processing tasks
        """
        # Data processing task
        self.processing_tasks.append(
            asyncio.create_task(self._data_processor())
        )
        
        # Statistics update task
        self.processing_tasks.append(
            asyncio.create_task(self._statistics_updater())
        )
        
        logger.info("✅ Processing tasks started")
    
    async def _data_processor(self):
        """
        Process incoming market data
        """
        logger.info("📊 Data processor started")
        
        while self.is_running:
            try:
                # Get data from queue with timeout
                data = await asyncio.wait_for(self.data_queue.get(), timeout=1.0)
                
                # Process the data
                await self._process_market_data(data)
                
                # Mark task as done
                self.data_queue.task_done()
                
                self.stats["messages_processed"] += 1
                
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"❌ Data processing error: {e}")
                self.stats["errors"] += 1
        
        logger.info("📊 Data processor stopped")
    
    async def _process_market_data(self, data: Dict[str, Any]):
        """
        Process and store market data
        """
        try:
            symbol = data.get('symbol')
            if not symbol:
                return
            
            # Store in database
            db_data = {
                'timestamp': datetime.fromtimestamp(data['timestamp'] / 1000, tz=timezone.utc),
                'symbol': symbol.replace('/', ''),  # BTCUSDT format
                'open_price': data['open'],
                'high_price': data['high'],
                'low_price': data['low'],
                'close_price': data['close'],
                'volume': data['volume'],
                'source': data.get('source', 'binance')
            }
            
            # Insert to database
            success = await self.db.insert_market_data(db_data)
            
            if success:
                # Cache latest data
                cache_key = f"ticker:{symbol.replace('/', '')}"
                await self.db.cache_set(cache_key, {
                    "open": data['open'],
                    "high": data['high'],
                    "low": data['low'],
                    "close": data['close'],
                    "volume": data['volume'],
                    "timestamp": db_data['timestamp'].isoformat()
                }, expire=60)
                
                # Broadcast to WebSocket clients
                await self._broadcast_market_data(symbol, data)
                
                self.stats["last_update"] = datetime.utcnow().isoformat()
            
        except Exception as e:
            logger.error(f"❌ Failed to process market data: {e}")
    
    async def _broadcast_market_data(self, symbol: str, data: Dict[str, Any]):
        """
        Broadcast market data to WebSocket clients
        """
        try:
            # Broadcast to symbol-specific channel
            symbol_channel = f"market_data_{symbol.replace('/', '')}"
            await self.ws_manager.broadcast_to_channel(symbol_channel, {
                "type": "market_data",
                "symbol": symbol,
                "data": data
            })
            
            # Broadcast to general market data channel
            await self.ws_manager.broadcast_to_channel("market_data", {
                "type": "market_data",
                "symbol": symbol,
                "data": data
            })
            
        except Exception as e:
            logger.error(f"❌ Failed to broadcast market data: {e}")
    
    async def subscribe_symbols(self, symbols: List[str]):
        """
        Subscribe to real-time data for symbols
        """
        for symbol in symbols:
            if symbol not in self.subscribed_symbols:
                try:
                    await self._subscribe_symbol(symbol)
                    self.subscribed_symbols.add(symbol)
                    logger.info(f"📈 Subscribed to {symbol}")
                except Exception as e:
                    logger.error(f"❌ Failed to subscribe to {symbol}: {e}")
        
        self.stats["active_symbols"] = len(self.subscribed_symbols)
    
    async def unsubscribe_symbols(self, symbols: List[str]):
        """
        Unsubscribe from real-time data for symbols
        """
        for symbol in symbols:
            if symbol in self.subscribed_symbols:
                try:
                    await self._unsubscribe_symbol(symbol)
                    self.subscribed_symbols.discard(symbol)
                    logger.info(f"📉 Unsubscribed from {symbol}")
                except Exception as e:
                    logger.error(f"❌ Failed to unsubscribe from {symbol}: {e}")
        
        self.stats["active_symbols"] = len(self.subscribed_symbols)
    
    async def _subscribe_symbol(self, symbol: str):
        """
        Subscribe to a single symbol via WebSocket
        """
        # For Binance WebSocket
        symbol_ws = symbol.replace('/', '').lower()  # btcusdt format
        ws_url = f"wss://stream.binance.com:9443/ws/{symbol_ws}@ticker"
        
        # Start WebSocket connection task
        task = asyncio.create_task(self._websocket_listener(symbol, ws_url))
        self.processing_tasks.append(task)
    
    async def _unsubscribe_symbol(self, symbol: str):
        """
        Unsubscribe from a single symbol
        """
        # Close WebSocket connection if exists
        if symbol in self.websocket_connections:
            try:
                await self.websocket_connections[symbol].close()
                del self.websocket_connections[symbol]
            except:
                pass
    
    async def _websocket_listener(self, symbol: str, ws_url: str):
        """
        Listen to WebSocket stream for a symbol
        """
        retry_count = 0
        max_retries = 5
        
        while self.is_running and symbol in self.subscribed_symbols and retry_count < max_retries:
            try:
                logger.info(f"🔌 Connecting to WebSocket for {symbol}")
                
                async with websockets.connect(ws_url) as websocket:
                    self.websocket_connections[symbol] = websocket
                    retry_count = 0  # Reset retry count on successful connection
                    
                    logger.info(f"✅ WebSocket connected for {symbol}")
                    
                    async for message in websocket:
                        if not self.is_running or symbol not in self.subscribed_symbols:
                            break
                        
                        try:
                            data = json.loads(message)
                            
                            # Convert Binance ticker format to our format
                            processed_data = {
                                'symbol': symbol,
                                'open': float(data['o']),
                                'high': float(data['h']),
                                'low': float(data['l']),
                                'close': float(data['c']),
                                'volume': float(data['v']),
                                'timestamp': int(data['E']),  # Event time
                                'source': 'binance'
                            }
                            
                            # Add to processing queue
                            await self.data_queue.put(processed_data)
                            self.stats["messages_received"] += 1
                            
                        except json.JSONDecodeError:
                            logger.warning(f"⚠️ Invalid JSON from {symbol} WebSocket")
                        except KeyError as e:
                            logger.warning(f"⚠️ Missing field in {symbol} data: {e}")
                        except Exception as e:
                            logger.error(f"❌ Error processing {symbol} message: {e}")
            
            except ConnectionClosed:
                logger.warning(f"⚠️ WebSocket connection closed for {symbol}")
            except WebSocketException as e:
                logger.error(f"❌ WebSocket error for {symbol}: {e}")
            except Exception as e:
                logger.error(f"❌ Unexpected error for {symbol}: {e}")
            
            retry_count += 1
            if retry_count < max_retries and self.is_running:
                wait_time = min(2 ** retry_count, 30)  # Exponential backoff, max 30 seconds
                logger.info(f"🔄 Retrying {symbol} connection in {wait_time} seconds...")
                await asyncio.sleep(wait_time)
        
        # Clean up
        if symbol in self.websocket_connections:
            del self.websocket_connections[symbol]
        
        if retry_count >= max_retries:
            logger.error(f"❌ Max retries reached for {symbol}, giving up")
            self.subscribed_symbols.discard(symbol)
    
    async def _statistics_updater(self):
        """
        Update service statistics periodically
        """
        while self.is_running:
            try:
                await asyncio.sleep(30)  # Update every 30 seconds
                
                # Update statistics in cache
                await self.db.cache_set("market_data_stats", self.stats, expire=60)
                
            except Exception as e:
                logger.error(f"❌ Statistics update error: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get service statistics
        """
        return {
            **self.stats,
            "subscribed_symbols": list(self.subscribed_symbols),
            "active_connections": len(self.websocket_connections),
            "queue_size": self.data_queue.qsize(),
            "timestamp": datetime.utcnow().isoformat()
        }
