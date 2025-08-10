#!/usr/bin/env python3
"""
Exchange API Routes
Exchange connection management and status endpoints
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging

from app.services.exchange_service import get_exchange_service, ExchangeType

logger = logging.getLogger("longorshort.api.exchange")

router = APIRouter()

@router.get("/status")
async def get_exchange_status():
    """Get exchange service connection status"""
    try:
        exchange_service = get_exchange_service()
        status = exchange_service.get_connection_status()
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "exchange_status": status
        }
    
    except Exception as e:
        logger.error(f"Failed to get exchange status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get exchange status: {e}")

@router.get("/health")
async def exchange_health_check():
    """Perform health check on exchange connections"""
    try:
        exchange_service = get_exchange_service()
        health = await exchange_service.health_check()
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "health": health
        }
    
    except Exception as e:
        logger.error(f"Exchange health check failed: {e}")
        raise HTTPException(status_code=500, detail=f"Exchange health check failed: {e}")

@router.get("/info")
async def get_exchange_info(
    exchange: Optional[str] = Query(default=None, description="Exchange name (binance, coinbase)")
):
    """Get exchange information and capabilities"""
    try:
        exchange_service = get_exchange_service()
        
        exchange_type = None
        if exchange:
            try:
                exchange_type = ExchangeType(exchange.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Unsupported exchange: {exchange}")
        
        info = await exchange_service.get_exchange_info(exchange_type)
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "exchange_info": info
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get exchange info: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get exchange info: {e}")

@router.post("/initialize")
async def initialize_exchange_service():
    """Initialize or reinitialize exchange service"""
    try:
        exchange_service = get_exchange_service()
        await exchange_service.initialize()
        
        return {
            "status": "success",
            "message": "Exchange service initialized successfully",
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error(f"Failed to initialize exchange service: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to initialize exchange service: {e}")

@router.get("/symbols")
async def get_exchange_symbols(
    exchange: Optional[str] = Query(default=None, description="Exchange name"),
    limit: int = Query(default=100, ge=1, le=500, description="Maximum number of symbols")
):
    """Get available symbols from exchange"""
    try:
        exchange_service = get_exchange_service()
        
        exchange_type = None
        if exchange:
            try:
                exchange_type = ExchangeType(exchange.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Unsupported exchange: {exchange}")
        
        symbols = await exchange_service.get_available_symbols(exchange_type)
        
        # Limit results
        if len(symbols) > limit:
            symbols = symbols[:limit]
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "symbols": symbols,
            "count": len(symbols),
            "exchange": exchange or "primary"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get exchange symbols: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get exchange symbols: {e}")

@router.get("/ticker/{symbol}")
async def get_exchange_ticker(
    symbol: str,
    exchange: Optional[str] = Query(default=None, description="Exchange name")
):
    """Get ticker from specific exchange"""
    try:
        exchange_service = get_exchange_service()
        
        exchange_type = None
        if exchange:
            try:
                exchange_type = ExchangeType(exchange.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Unsupported exchange: {exchange}")
        
        ticker = await exchange_service.get_ticker(symbol.upper(), exchange_type)
        
        if not ticker:
            raise HTTPException(status_code=404, detail=f"Ticker not found for {symbol}")
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "ticker": {
                "symbol": ticker.symbol,
                "timestamp": ticker.timestamp.isoformat(),
                "open": ticker.open,
                "high": ticker.high,
                "low": ticker.low,
                "close": ticker.close,
                "volume": ticker.volume,
                "bid": ticker.bid,
                "ask": ticker.ask,
                "change": ticker.change,
                "change_percent": ticker.change_percent
            },
            "exchange": exchange or "primary"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get exchange ticker: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get exchange ticker: {e}")

@router.get("/multiple-tickers")
async def get_multiple_exchange_tickers(
    symbols: str = Query(..., description="Comma-separated list of symbols"),
    exchange: Optional[str] = Query(default=None, description="Exchange name")
):
    """Get multiple tickers from exchange"""
    try:
        exchange_service = get_exchange_service()
        
        # Parse symbols
        symbol_list = [s.strip().upper() for s in symbols.split(',') if s.strip()]
        if not symbol_list:
            raise HTTPException(status_code=400, detail="No valid symbols provided")
        
        if len(symbol_list) > 20:
            raise HTTPException(status_code=400, detail="Maximum 20 symbols allowed")
        
        exchange_type = None
        if exchange:
            try:
                exchange_type = ExchangeType(exchange.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Unsupported exchange: {exchange}")
        
        tickers = await exchange_service.get_multiple_tickers(symbol_list, exchange_type)
        
        # Convert to API format
        ticker_data = {}
        for symbol, ticker in tickers.items():
            ticker_data[symbol] = {
                "timestamp": ticker.timestamp.isoformat(),
                "open": ticker.open,
                "high": ticker.high,
                "low": ticker.low,
                "close": ticker.close,
                "volume": ticker.volume,
                "bid": ticker.bid,
                "ask": ticker.ask,
                "change": ticker.change,
                "change_percent": ticker.change_percent
            }
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "tickers": ticker_data,
            "requested": len(symbol_list),
            "received": len(ticker_data),
            "exchange": exchange or "primary"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get multiple tickers: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get multiple tickers: {e}")

@router.get("/historical/{symbol}")
async def get_exchange_historical(
    symbol: str,
    timeframe: str = Query(default="1h", description="Timeframe (1m, 5m, 15m, 1h, 4h, 1d)"),
    limit: int = Query(default=100, ge=1, le=1000, description="Number of candles"),
    exchange: Optional[str] = Query(default=None, description="Exchange name")
):
    """Get historical data from specific exchange"""
    try:
        exchange_service = get_exchange_service()
        
        exchange_type = None
        if exchange:
            try:
                exchange_type = ExchangeType(exchange.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Unsupported exchange: {exchange}")
        
        historical_data = await exchange_service.get_historical_data(
            symbol=symbol.upper(),
            timeframe=timeframe,
            limit=limit,
            exchange_type=exchange_type
        )
        
        if not historical_data:
            raise HTTPException(status_code=404, detail=f"No historical data found for {symbol}")
        
        # Convert to API format
        ohlcv_data = []
        for candle in historical_data:
            ohlcv_data.append({
                "timestamp": candle.timestamp.isoformat(),
                "open": candle.open,
                "high": candle.high,
                "low": candle.low,
                "close": candle.close,
                "volume": candle.volume
            })
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "symbol": symbol.upper(),
            "timeframe": timeframe,
            "data": ohlcv_data,
            "count": len(ohlcv_data),
            "exchange": exchange or "primary"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get historical data: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get historical data: {e}")

@router.get("/supported-exchanges")
async def get_supported_exchanges():
    """Get list of supported exchanges"""
    exchanges = [
        {
            "id": "binance",
            "name": "Binance",
            "description": "Global cryptocurrency exchange",
            "supported_features": [
                "spot_trading",
                "real_time_data",
                "historical_data",
                "websockets"
            ]
        },
        {
            "id": "coinbase",
            "name": "Coinbase Pro",
            "description": "Professional cryptocurrency exchange",
            "supported_features": [
                "spot_trading",
                "real_time_data",
                "historical_data",
                "websockets"
            ]
        }
    ]
    
    return {
        "status": "success",
        "timestamp": datetime.now().isoformat(),
        "exchanges": exchanges,
        "count": len(exchanges)
    }
