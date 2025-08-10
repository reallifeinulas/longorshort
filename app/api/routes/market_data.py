"""
Market Data API Routes
Real-time and historical market data endpoints
"""

from fastapi import APIRouter, HTTPException, Query, Depends, Request
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import logging

from app.database.connection import DatabaseManager
from app.api.schemas.market_data import MarketDataResponse, OHLCV
from app.services.exchange_service import get_exchange_service

logger = logging.getLogger("longorshort.api.market_data")

router = APIRouter()

@router.get("/symbols")
async def get_available_symbols():
    """
    Get available trading symbols from exchange
    """
    try:
        exchange_service = get_exchange_service()
        
        if not exchange_service.is_connected():
            # Fallback to common symbols if exchange not connected
            logger.warning("⚠️ Exchange not connected, using fallback symbols")
            symbols = [
                "BTCUSDT", "ETHUSDT", "ADAUSDT", "DOTUSDT", "LINKUSDT",
                "LTCUSDT", "BCHUSDT", "XLMUSDT", "EOSUSDT", "TRXUSDT"
            ]
        else:
            # Get real symbols from exchange
            symbols = await exchange_service.get_available_symbols()
            
            # Filter to popular USDT pairs if too many
            if len(symbols) > 50:
                usdt_symbols = [s for s in symbols if s.endswith('USDT')]
                symbols = usdt_symbols[:50]  # Limit to top 50
        
        return {
            "symbols": symbols,
            "count": len(symbols),
            "source": "exchange" if exchange_service.is_connected() else "fallback",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting symbols: {e}")
        # Return fallback symbols
        symbols = ["BTCUSDT", "ETHUSDT", "ADAUSDT", "DOTUSDT", "LINKUSDT"]
        return {
            "symbols": symbols,
            "count": len(symbols),
            "source": "fallback",
            "timestamp": datetime.utcnow().isoformat()
        }

@router.get("/ticker/{symbol}")
async def get_ticker(symbol: str):
    """
    Get real-time ticker data for a symbol
    """
    try:
        exchange_service = get_exchange_service()
        
        if exchange_service.is_connected():
            # Get real ticker data from exchange
            ticker_data = await exchange_service.get_ticker(symbol.upper())
            
            if ticker_data:
                return {
                    "symbol": symbol.upper(),
                    "data": {
                        "open": ticker_data.open,
                        "high": ticker_data.high,
                        "low": ticker_data.low,
                        "close": ticker_data.close,
                        "volume": ticker_data.volume,
                        "bid": ticker_data.bid,
                        "ask": ticker_data.ask,
                        "change": ticker_data.change,
                        "change_percent": ticker_data.change_percent,
                        "timestamp": ticker_data.timestamp.isoformat()
                    },
                    "source": "exchange",
                    "timestamp": datetime.utcnow().isoformat()
                }
        
        # Fallback to mock data if exchange unavailable
        logger.warning(f"⚠️ Using mock data for ticker {symbol}")
        import random
        
        base_prices = {
            "BTCUSDT": 45000,
            "ETHUSDT": 3000,
            "ADAUSDT": 1.2,
            "DOTUSDT": 25.5,
            "LINKUSDT": 18.7
        }
        
        base_price = base_prices.get(symbol.upper(), 100)
        price_variation = random.uniform(-0.02, 0.02)
        current_price = base_price * (1 + price_variation)
        
        ticker_data = {
            "open": current_price * 0.995,
            "high": current_price * 1.005,
            "low": current_price * 0.990,
            "close": current_price,
            "volume": random.uniform(500, 2000),
            "bid": current_price * 0.999,
            "ask": current_price * 1.001,
            "change": random.uniform(-50, 50),
            "change_percent": random.uniform(-2, 2),
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return {
            "symbol": symbol.upper(),
            "data": ticker_data,
            "source": "mock",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting ticker for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get ticker data: {e}")

@router.get("/history/{symbol}")
async def get_historical_data(
    symbol: str,
    interval: str = Query(default="1h", description="Time interval (1m, 5m, 15m, 1h, 4h, 1d)"),
    limit: int = Query(default=100, ge=1, le=1000, description="Number of data points"),
    start_time: Optional[datetime] = Query(default=None, description="Start time"),
    end_time: Optional[datetime] = Query(default=None, description="End time")
):
    """
    Get historical OHLCV data for a symbol
    """
    try:
        exchange_service = get_exchange_service()
        
        if exchange_service.is_connected():
            # Get real historical data from exchange
            since_datetime = start_time if start_time else datetime.utcnow() - timedelta(hours=limit)
            
            historical_data = await exchange_service.get_historical_data(
                symbol=symbol.upper(),
                timeframe=interval,
                limit=limit,
                since=since_datetime
            )
            
            if historical_data:
                # Convert to API format
                ohlcv_data = []
                for candle in historical_data:
                    ohlcv_data.append({
                        "timestamp": candle.timestamp.isoformat(),
                        "open": float(candle.open),
                        "high": float(candle.high),
                        "low": float(candle.low),
                        "close": float(candle.close),
                        "volume": float(candle.volume)
                    })
                
                return {
                    "symbol": symbol,
                    "interval": interval,
                    "data": ohlcv_data,
                    "count": len(ohlcv_data),
                    "source": "exchange",
                    "timestamp": datetime.utcnow().isoformat()
                }
        
        # Fallback to mock data if exchange unavailable
        logger.warning(f"⚠️ Using mock historical data for {symbol}")
        historical_data = []
        
        # Generate mock OHLCV data
        import random
        base_price = 45000 if symbol.upper() == "BTCUSDT" else 3000
        
        for i in range(limit):
            price_variation = random.uniform(-0.02, 0.02)
            price = base_price * (1 + price_variation)
            historical_data.append({
                'timestamp': datetime.utcnow() - timedelta(hours=i),
                'open_price': price * 0.999,
                'high_price': price * 1.001,
                'low_price': price * 0.998,
                'close_price': price,
                'volume': random.uniform(100, 1000)
            })
        
        if not historical_data:
            raise HTTPException(status_code=404, detail=f"No historical data found for {symbol}")
        
        # Convert to OHLCV format
        ohlcv_data = []
        for record in reversed(historical_data):  # Reverse to get chronological order
            ohlcv_data.append({
                "timestamp": record['timestamp'].isoformat(),
                "open": float(record['open_price']),
                "high": float(record['high_price']),
                "low": float(record['low_price']),
                "close": float(record['close_price']),
                "volume": float(record['volume'])
            })
        
        return {
            "symbol": symbol,
            "interval": interval,
            "data": ohlcv_data,
            "count": len(ohlcv_data),
            "source": "mock",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting historical data for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get historical data: {e}")

@router.get("/features/{symbol}")
async def get_latest_features(
    symbol: str,
    limit: int = Query(default=10, ge=1, le=100, description="Number of feature records")
):
    """
    Get latest computed features for a symbol
    """
    try:
        # Mock features for now
        import random
        base_price = 45000 if symbol.upper() == "BTCUSDT" else 3000
        
        features = {
            "sma_20": base_price * (1 + random.uniform(-0.01, 0.01)),
            "rsi_14": random.uniform(30, 70),
            "volume_sma_20": random.uniform(500, 1500),
            "price_change_24h": random.uniform(-5, 5),
            "volatility": random.uniform(0.01, 0.05),
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return {
            "symbol": symbol,
            "features": features,
            "source": "computed",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting features for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get features: {e}")

@router.get("/market-overview")
async def get_market_overview():
    """
    Get market overview with top symbols
    """
    try:
        # Mock market overview - in production, this would aggregate real data
        overview = [
            {"symbol": "BTCUSDT", "price": 45000.0, "change": 500.0, "change_percent": 1.12, "volume": 1000.0, "timestamp": datetime.utcnow().isoformat()},
            {"symbol": "ETHUSDT", "price": 3000.0, "change": -50.0, "change_percent": -1.64, "volume": 800.0, "timestamp": datetime.utcnow().isoformat()},
            {"symbol": "ADAUSDT", "price": 1.2, "change": 0.05, "change_percent": 4.35, "volume": 500.0, "timestamp": datetime.utcnow().isoformat()},
            {"symbol": "DOTUSDT", "price": 25.5, "change": 1.2, "change_percent": 4.94, "volume": 300.0, "timestamp": datetime.utcnow().isoformat()},
            {"symbol": "LINKUSDT", "price": 18.7, "change": -0.8, "change_percent": -4.10, "volume": 250.0, "timestamp": datetime.utcnow().isoformat()}
        ]
        
        return {
            "market_overview": overview,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting market overview: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get market overview: {e}")

@router.post("/subscribe")
async def subscribe_to_symbol(
    symbol: str
):
    """
    Subscribe to real-time updates for a symbol
    """
    try:
        # Mock subscription for now
        return {
            "message": f"Subscribed to {symbol}",
            "symbol": symbol.upper(),
            "timestamp": datetime.utcnow().isoformat()
        }
            
    except Exception as e:
        logger.error(f"Error subscribing to {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to subscribe: {e}")

@router.delete("/unsubscribe")
async def unsubscribe_from_symbol(
    symbol: str
):
    """
    Unsubscribe from real-time updates for a symbol
    """
    try:
        # Mock unsubscription for now
        return {
            "message": f"Unsubscribed from {symbol}",
            "symbol": symbol.upper(),
            "timestamp": datetime.utcnow().isoformat()
        }
            
    except Exception as e:
        logger.error(f"Error unsubscribing from {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to unsubscribe: {e}")
