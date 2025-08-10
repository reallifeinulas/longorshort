"""
Database Connection Manager
PostgreSQL + TimescaleDB integration
"""

import asyncio
import asyncpg
import redis.asyncio as redis
from typing import Optional, Dict, Any, List
import logging
from datetime import datetime, timezone
import json

from app.config.settings import get_settings

logger = logging.getLogger("longorshort.database")

class DatabaseManager:
    """
    Manages PostgreSQL and Redis connections
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.postgres_pool: Optional[asyncpg.Pool] = None
        self.redis_client: Optional[redis.Redis] = None
        self._initialized = False
    
    async def initialize(self):
        """Initialize database connections"""
        if self._initialized:
            return
        
        try:
            # Initialize PostgreSQL connection pool
            logger.info("🐘 Connecting to PostgreSQL...")
            self.postgres_pool = await asyncpg.create_pool(
                self.settings.database.postgres_url,
                min_size=5,
                max_size=20,
                command_timeout=60
            )
            
            # Test PostgreSQL connection
            async with self.postgres_pool.acquire() as conn:
                await conn.execute("SELECT 1")
            logger.info("✅ PostgreSQL connected successfully")
            
            # Initialize Redis connection
            logger.info("📨 Connecting to Redis...")
            self.redis_client = redis.from_url(
                self.settings.database.redis_url,
                decode_responses=True
            )
            
            # Test Redis connection
            await self.redis_client.ping()
            logger.info("✅ Redis connected successfully")
            
            # Create database tables
            await self._create_tables()
            
            self._initialized = True
            logger.info("✅ Database initialization completed")
            
        except Exception as e:
            logger.error(f"❌ Database initialization failed: {e}")
            raise
    
    async def close(self):
        """Close database connections"""
        if self.postgres_pool:
            await self.postgres_pool.close()
            logger.info("📤 PostgreSQL connection closed")
        
        if self.redis_client:
            await self.redis_client.close()
            logger.info("📤 Redis connection closed")
    
    async def _create_tables(self):
        """Create necessary database tables"""
        logger.info("🏗️ Creating database tables...")
        
        async with self.postgres_pool.acquire() as conn:
            # Enable TimescaleDB extension
            try:
                await conn.execute("CREATE EXTENSION IF NOT EXISTS timescaledb;")
                logger.info("✅ TimescaleDB extension enabled")
            except Exception as e:
                logger.warning(f"⚠️ TimescaleDB extension not available: {e}")
            
            # Market data table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS market_data (
                    id BIGSERIAL PRIMARY KEY,
                    timestamp TIMESTAMPTZ NOT NULL,
                    symbol VARCHAR(20) NOT NULL,
                    open_price DECIMAL(20, 8) NOT NULL,
                    high_price DECIMAL(20, 8) NOT NULL,
                    low_price DECIMAL(20, 8) NOT NULL,
                    close_price DECIMAL(20, 8) NOT NULL,
                    volume DECIMAL(20, 8) NOT NULL,
                    source VARCHAR(50) DEFAULT 'binance',
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)
            
            # Create hypertable for TimescaleDB (if available)
            try:
                await conn.execute("""
                    SELECT create_hypertable('market_data', 'timestamp', 
                                           if_not_exists => TRUE);
                """)
                logger.info("✅ market_data hypertable created")
            except Exception as e:
                logger.info("ℹ️ Using regular table for market_data")
            
            # Create indexes
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_market_data_symbol_timestamp 
                ON market_data (symbol, timestamp DESC);
            """)
            
            # Features table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS features (
                    id BIGSERIAL PRIMARY KEY,
                    timestamp TIMESTAMPTZ NOT NULL,
                    symbol VARCHAR(20) NOT NULL,
                    features JSONB NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)
            
            # Create hypertable for features
            try:
                await conn.execute("""
                    SELECT create_hypertable('features', 'timestamp', 
                                           if_not_exists => TRUE);
                """)
            except:
                pass
            
            # Trades table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS trades (
                    id BIGSERIAL PRIMARY KEY,
                    timestamp TIMESTAMPTZ NOT NULL,
                    symbol VARCHAR(20) NOT NULL,
                    side VARCHAR(10) NOT NULL, -- 'buy' or 'sell'
                    quantity DECIMAL(20, 8) NOT NULL,
                    price DECIMAL(20, 8) NOT NULL,
                    confidence DECIMAL(5, 4), -- Model confidence
                    strategy VARCHAR(50),
                    status VARCHAR(20) DEFAULT 'pending', -- pending, executed, cancelled
                    exchange_order_id VARCHAR(100),
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)
            
            # Positions table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS positions (
                    id BIGSERIAL PRIMARY KEY,
                    symbol VARCHAR(20) NOT NULL,
                    quantity DECIMAL(20, 8) NOT NULL,
                    avg_price DECIMAL(20, 8) NOT NULL,
                    unrealized_pnl DECIMAL(20, 8) DEFAULT 0,
                    realized_pnl DECIMAL(20, 8) DEFAULT 0,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW(),
                    UNIQUE(symbol)
                );
            """)
            
            # Portfolio history table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS portfolio_history (
                    id BIGSERIAL PRIMARY KEY,
                    timestamp TIMESTAMPTZ NOT NULL,
                    total_value DECIMAL(20, 8) NOT NULL,
                    cash_balance DECIMAL(20, 8) NOT NULL,
                    positions_value DECIMAL(20, 8) NOT NULL,
                    daily_pnl DECIMAL(20, 8) DEFAULT 0,
                    total_pnl DECIMAL(20, 8) DEFAULT 0,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)
            
            # Model performance table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS model_performance (
                    id BIGSERIAL PRIMARY KEY,
                    timestamp TIMESTAMPTZ NOT NULL,
                    model_version VARCHAR(50) NOT NULL,
                    accuracy DECIMAL(5, 4),
                    precision_score DECIMAL(5, 4),
                    recall_score DECIMAL(5, 4),
                    f1_score DECIMAL(5, 4),
                    total_trades INTEGER DEFAULT 0,
                    winning_trades INTEGER DEFAULT 0,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)
            
        logger.info("✅ Database tables created successfully")
    
    # Market Data Methods
    async def insert_market_data(self, data: Dict[str, Any]) -> bool:
        """Insert market data record"""
        try:
            async with self.postgres_pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO market_data 
                    (timestamp, symbol, open_price, high_price, low_price, 
                     close_price, volume, source)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """, 
                    data['timestamp'],
                    data['symbol'],
                    data['open_price'],
                    data['high_price'],
                    data['low_price'],
                    data['close_price'],
                    data['volume'],
                    data.get('source', 'binance')
                )
            return True
        except Exception as e:
            logger.error(f"❌ Failed to insert market data: {e}")
            return False
    
    async def get_latest_market_data(self, symbol: str, limit: int = 100) -> List[Dict]:
        """Get latest market data for symbol"""
        try:
            async with self.postgres_pool.acquire() as conn:
                rows = await conn.fetch("""
                    SELECT * FROM market_data 
                    WHERE symbol = $1 
                    ORDER BY timestamp DESC 
                    LIMIT $2
                """, symbol, limit)
                
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"❌ Failed to get market data: {e}")
            return []
    
    # Features Methods
    async def insert_features(self, timestamp: datetime, symbol: str, features: Dict) -> bool:
        """Insert feature data"""
        try:
            async with self.postgres_pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO features (timestamp, symbol, features)
                    VALUES ($1, $2, $3)
                """, timestamp, symbol, json.dumps(features))
            return True
        except Exception as e:
            logger.error(f"❌ Failed to insert features: {e}")
            return False
    
    # Trading Methods
    async def insert_trade(self, trade_data: Dict[str, Any]) -> Optional[int]:
        """Insert trade record"""
        try:
            async with self.postgres_pool.acquire() as conn:
                trade_id = await conn.fetchval("""
                    INSERT INTO trades 
                    (timestamp, symbol, side, quantity, price, confidence, strategy, status)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    RETURNING id
                """,
                    trade_data['timestamp'],
                    trade_data['symbol'],
                    trade_data['side'],
                    trade_data['quantity'],
                    trade_data['price'],
                    trade_data.get('confidence'),
                    trade_data.get('strategy'),
                    trade_data.get('status', 'pending')
                )
            return trade_id
        except Exception as e:
            logger.error(f"❌ Failed to insert trade: {e}")
            return None
    
    # Redis Cache Methods
    async def cache_set(self, key: str, value: Any, expire: Optional[int] = None):
        """Set value in Redis cache"""
        try:
            if isinstance(value, dict):
                value = json.dumps(value)
            await self.redis_client.set(key, value, ex=expire)
        except Exception as e:
            logger.error(f"❌ Redis cache set failed: {e}")
    
    async def cache_get(self, key: str) -> Optional[Any]:
        """Get value from Redis cache"""
        try:
            value = await self.redis_client.get(key)
            if value:
                try:
                    return json.loads(value)
                except:
                    return value
            return None
        except Exception as e:
            logger.error(f"❌ Redis cache get failed: {e}")
            return None
    
    async def cache_delete(self, key: str):
        """Delete value from Redis cache"""
        try:
            await self.redis_client.delete(key)
        except Exception as e:
            logger.error(f"❌ Redis cache delete failed: {e}")
    
    # Health check
    async def health_check(self) -> Dict[str, Any]:
        """Check database health"""
        health = {
            "postgres": {"status": "unknown", "latency_ms": None},
            "redis": {"status": "unknown", "latency_ms": None}
        }
        
        # Test PostgreSQL
        try:
            start_time = asyncio.get_event_loop().time()
            async with self.postgres_pool.acquire() as conn:
                await conn.execute("SELECT 1")
            latency = (asyncio.get_event_loop().time() - start_time) * 1000
            health["postgres"] = {"status": "healthy", "latency_ms": round(latency, 2)}
        except Exception as e:
            health["postgres"] = {"status": "unhealthy", "error": str(e)}
        
        # Test Redis
        try:
            start_time = asyncio.get_event_loop().time()
            await self.redis_client.ping()
            latency = (asyncio.get_event_loop().time() - start_time) * 1000
            health["redis"] = {"status": "healthy", "latency_ms": round(latency, 2)}
        except Exception as e:
            health["redis"] = {"status": "unhealthy", "error": str(e)}
        
        return health
