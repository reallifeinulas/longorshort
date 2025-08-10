#!/usr/bin/env python3
"""
Database Setup Script
Sets up PostgreSQL database with initial schema and sample data
"""

import asyncio
import asyncpg
import redis.asyncio as redis
import os
import sys
from datetime import datetime, timezone, timedelta
import logging
from pathlib import Path

# Add app to path
sys.path.append(str(Path(__file__).parent.parent))

from app.config.settings import get_settings
from app.database.connection import DatabaseManager

logger = logging.getLogger(__name__)

class DatabaseSetup:
    """Database setup and initialization"""
    
    def __init__(self):
        self.settings = get_settings()
        self.db_manager = None
    
    async def check_postgresql_connection(self):
        """Check if PostgreSQL is running and accessible"""
        try:
            conn = await asyncpg.connect(
                host=self.settings.database.postgres_host,
                port=self.settings.database.postgres_port,
                user=self.settings.database.postgres_user,
                password=self.settings.database.postgres_password,
                database='postgres'  # Connect to default database first
            )
            
            # Test connection
            result = await conn.fetchval("SELECT version()")
            print(f"✅ PostgreSQL connected: {result[:50]}...")
            
            await conn.close()
            return True
            
        except Exception as e:
            print(f"❌ PostgreSQL connection failed: {e}")
            print(f"📋 Expected connection: {self.settings.database.postgres_host}:{self.settings.database.postgres_port}")
            return False
    
    async def check_redis_connection(self):
        """Check if Redis is running and accessible"""
        try:
            redis_client = redis.from_url(self.settings.database.redis_url)
            
            # Test connection
            await redis_client.ping()
            info = await redis_client.info('server')
            redis_version = info.get('redis_version', 'unknown')
            print(f"✅ Redis connected: version {redis_version}")
            
            await redis_client.close()
            return True
            
        except Exception as e:
            print(f"❌ Redis connection failed: {e}")
            print(f"📋 Expected connection: {self.settings.database.redis_url}")
            return False
    
    async def create_database_if_not_exists(self):
        """Create database if it doesn't exist"""
        try:
            # Connect to postgres database
            conn = await asyncpg.connect(
                host=self.settings.database.postgres_host,
                port=self.settings.database.postgres_port,
                user=self.settings.database.postgres_user,
                password=self.settings.database.postgres_password,
                database='postgres'
            )
            
            # Check if database exists
            db_exists = await conn.fetchval(
                "SELECT 1 FROM pg_database WHERE datname = $1",
                self.settings.database.postgres_db
            )
            
            if not db_exists:
                print(f"🏗️ Creating database: {self.settings.database.postgres_db}")
                await conn.execute(f"CREATE DATABASE {self.settings.database.postgres_db}")
                print("✅ Database created successfully")
            else:
                print(f"✅ Database already exists: {self.settings.database.postgres_db}")
            
            await conn.close()
            return True
            
        except Exception as e:
            print(f"❌ Database creation failed: {e}")
            return False
    
    async def initialize_database_schema(self):
        """Initialize database with tables and extensions"""
        try:
            self.db_manager = DatabaseManager()
            await self.db_manager.initialize()
            print("✅ Database schema initialized successfully")
            return True
            
        except Exception as e:
            print(f"❌ Database schema initialization failed: {e}")
            return False
    
    async def insert_sample_data(self):
        """Insert sample market data for testing"""
        try:
            print("📊 Inserting sample market data...")
            
            # Sample BTCUSDT data
            base_price = 45000.0
            base_time = datetime.now(timezone.utc) - timedelta(hours=24)
            
            sample_data = []
            for i in range(100):  # 100 hours of data
                timestamp = base_time + timedelta(hours=i)
                
                # Simple price simulation
                price_change = (i % 10 - 5) * 100  # Random-ish walk
                price = base_price + price_change + (i * 50)  # Slight uptrend
                
                data = {
                    'timestamp': timestamp,
                    'symbol': 'BTCUSDT',
                    'open_price': price - 50,
                    'high_price': price + 200,
                    'low_price': price - 200,
                    'close_price': price,
                    'volume': 1000 + (i * 10),
                    'source': 'sample_data'
                }
                
                await self.db_manager.insert_market_data(data)
                sample_data.append(data)
            
            print(f"✅ Inserted {len(sample_data)} sample market data records")
            
            # Insert sample for other symbols
            for symbol in ['ETHUSDT', 'ADAUSDT']:
                base_price = 3000.0 if symbol == 'ETHUSDT' else 1.20
                
                for i in range(50):
                    timestamp = base_time + timedelta(hours=i)
                    price_change = (i % 8 - 4) * (100 if symbol == 'ETHUSDT' else 0.05)
                    price = base_price + price_change
                    
                    data = {
                        'timestamp': timestamp,
                        'symbol': symbol,
                        'open_price': price - (50 if symbol == 'ETHUSDT' else 0.02),
                        'high_price': price + (100 if symbol == 'ETHUSDT' else 0.05),
                        'low_price': price - (100 if symbol == 'ETHUSDT' else 0.05),
                        'close_price': price,
                        'volume': 500 + (i * 5),
                        'source': 'sample_data'
                    }
                    
                    await self.db_manager.insert_market_data(data)
            
            print("✅ Sample data insertion completed")
            return True
            
        except Exception as e:
            print(f"❌ Sample data insertion failed: {e}")
            return False
    
    async def test_database_operations(self):
        """Test basic database operations"""
        try:
            print("🧪 Testing database operations...")
            
            # Test market data retrieval
            btc_data = await self.db_manager.get_latest_market_data('BTCUSDT', limit=5)
            if btc_data:
                print(f"✅ Retrieved {len(btc_data)} BTC records")
                latest = btc_data[0]
                print(f"   Latest BTC price: ${latest['close_price']:,.2f}")
            
            # Test cache operations
            await self.db_manager.cache_set('test_key', {'message': 'Hello Redis!'}, expire=10)
            cached_data = await self.db_manager.cache_get('test_key')
            if cached_data:
                print(f"✅ Redis cache test successful: {cached_data['message']}")
            
            # Test health check
            health = await self.db_manager.health_check()
            print(f"✅ Health check completed:")
            for service, status in health.items():
                if isinstance(status, dict):
                    print(f"   {service}: {status.get('status', 'unknown')}")
            
            return True
            
        except Exception as e:
            print(f"❌ Database operations test failed: {e}")
            return False
    
    async def cleanup(self):
        """Clean up connections"""
        if self.db_manager:
            await self.db_manager.close()

async def main():
    """Main setup function"""
    print("🐘 LongOrShort Database Setup")
    print("=" * 50)
    
    setup = DatabaseSetup()
    
    try:
        # Step 1: Check PostgreSQL connection
        print("\n1️⃣ Checking PostgreSQL connection...")
        if not await setup.check_postgresql_connection():
            print("\n❌ PostgreSQL is not running or not accessible")
            print("🔧 Start PostgreSQL with Docker:")
            print("   docker run -d --name postgres-longorshort \\")
            print("     -e POSTGRES_PASSWORD=trading123 \\")
            print("     -e POSTGRES_USER=longorshort \\")
            print("     -e POSTGRES_DB=longorshort_db \\")
            print("     -p 5432:5432 \\")
            print("     timescale/timescaledb:latest-pg15")
            return False
        
        # Step 2: Check Redis connection
        print("\n2️⃣ Checking Redis connection...")
        if not await setup.check_redis_connection():
            print("\n❌ Redis is not running or not accessible")
            print("🔧 Start Redis with Docker:")
            print("   docker run -d --name redis-longorshort \\")
            print("     -p 6379:6379 \\")
            print("     redis:7-alpine")
            return False
        
        # Step 3: Create database
        print("\n3️⃣ Creating database...")
        if not await setup.create_database_if_not_exists():
            return False
        
        # Step 4: Initialize schema
        print("\n4️⃣ Initializing database schema...")
        if not await setup.initialize_database_schema():
            return False
        
        # Step 5: Insert sample data
        print("\n5️⃣ Inserting sample data...")
        if not await setup.insert_sample_data():
            return False
        
        # Step 6: Test operations
        print("\n6️⃣ Testing database operations...")
        if not await setup.test_database_operations():
            return False
        
        print("\n" + "=" * 50)
        print("🎉 Database setup completed successfully!")
        print("✅ PostgreSQL + TimescaleDB ready")
        print("✅ Redis cache ready")
        print("✅ Schema initialized")
        print("✅ Sample data loaded")
        print("✅ All tests passed")
        print("\n🚀 You can now start the API:")
        print("   python start_api.py")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Setup failed: {e}")
        return False
    
    finally:
        await setup.cleanup()

if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(level=logging.INFO)
    
    # Run setup
    success = asyncio.run(main())
    sys.exit(0 if success else 1)

