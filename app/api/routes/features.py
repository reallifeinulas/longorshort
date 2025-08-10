"""
Feature API Routes
Real-time technical analysis and feature computation endpoints
"""

from fastapi import APIRouter, HTTPException, Query, Request, BackgroundTasks
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import logging
import asyncio

from app.services.feature_engine import FeatureEngine, FeatureResult

logger = logging.getLogger("longorshort.api.features")

router = APIRouter()

# Global feature engine instance
feature_engine = None

async def get_feature_engine() -> FeatureEngine:
    """Get or create feature engine instance"""
    global feature_engine
    if feature_engine is None:
        feature_engine = FeatureEngine()
        await feature_engine.start()
    return feature_engine

@router.get("/compute/{symbol}")
async def compute_features(
    symbol: str,
    force_recompute: bool = Query(default=False, description="Force recomputation even if cached")
):
    """
    Compute technical features for a symbol
    """
    try:
        engine = await get_feature_engine()
        
        # Add some mock price data if none exists
        if symbol.upper() not in engine.price_history:
            await _add_mock_price_data(engine, symbol.upper())
        
        # Compute features
        if force_recompute or symbol.upper() not in engine.feature_cache:
            result = await engine.compute_features(symbol.upper())
        else:
            result = await engine.get_latest_features(symbol.upper())
        
        if not result:
            raise HTTPException(status_code=404, detail=f"Could not compute features for {symbol}")
        
        return {
            "symbol": result.symbol,
            "timestamp": result.timestamp.isoformat(),
            "features": result.features,
            "signal": result.signal,
            "confidence": result.confidence,
            "feature_count": len(result.features)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Feature computation error for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Feature computation failed: {e}")

@router.get("/latest/{symbol}")
async def get_latest_features(symbol: str):
    """
    Get latest computed features for a symbol
    """
    try:
        engine = await get_feature_engine()
        result = await engine.get_latest_features(symbol.upper())
        
        if not result:
            # Try to compute if not available
            if symbol.upper() not in engine.price_history:
                await _add_mock_price_data(engine, symbol.upper())
            
            result = await engine.compute_features(symbol.upper())
            
            if not result:
                raise HTTPException(status_code=404, detail=f"No features available for {symbol}")
        
        return {
            "symbol": result.symbol,
            "timestamp": result.timestamp.isoformat(),
            "features": result.features,
            "signal": result.signal,
            "confidence": result.confidence,
            "age_seconds": (datetime.now() - result.timestamp).total_seconds()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Latest features error for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get latest features: {e}")

@router.post("/batch-compute")
async def batch_compute_features(
    symbols: List[str],
    background_tasks: BackgroundTasks
):
    """
    Compute features for multiple symbols
    """
    try:
        engine = await get_feature_engine()
        
        # Add mock data for any missing symbols
        for symbol in symbols:
            if symbol.upper() not in engine.price_history:
                await _add_mock_price_data(engine, symbol.upper())
        
        # Compute features for all symbols
        results = await engine.batch_compute_features([s.upper() for s in symbols])
        
        response = {}
        for symbol, result in results.items():
            response[symbol] = {
                "timestamp": result.timestamp.isoformat(),
                "features": result.features,
                "signal": result.signal,
                "confidence": result.confidence,
                "feature_count": len(result.features)
            }
        
        return {
            "symbols": list(response.keys()),
            "results": response,
            "computed_count": len(response),
            "requested_count": len(symbols),
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Batch feature computation error: {e}")
        raise HTTPException(status_code=500, detail=f"Batch computation failed: {e}")

@router.get("/signals/{symbol}")
async def get_trading_signals(
    symbol: str,
    include_features: bool = Query(default=False, description="Include feature details")
):
    """
    Get trading signals for a symbol
    """
    try:
        engine = await get_feature_engine()
        result = await engine.get_latest_features(symbol.upper())
        
        if not result:
            # Try to compute if not available
            if symbol.upper() not in engine.price_history:
                await _add_mock_price_data(engine, symbol.upper())
            
            result = await engine.compute_features(symbol.upper())
            
            if not result:
                raise HTTPException(status_code=404, detail=f"No signals available for {symbol}")
        
        response = {
            "symbol": result.symbol,
            "signal": result.signal,
            "confidence": result.confidence,
            "timestamp": result.timestamp.isoformat(),
            "recommendation": _get_recommendation(result.signal, result.confidence)
        }
        
        if include_features:
            response["features"] = result.features
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Trading signals error for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get trading signals: {e}")

@router.get("/market-signals")
async def get_market_signals(
    symbols: Optional[List[str]] = Query(default=None, description="Symbols to analyze"),
    min_confidence: float = Query(default=0.6, ge=0.0, le=1.0, description="Minimum confidence level")
):
    """
    Get trading signals for multiple symbols
    """
    try:
        # Default symbols if none provided
        if not symbols:
            symbols = ["BTCUSDT", "ETHUSDT", "ADAUSDT", "DOTUSDT", "LINKUSDT"]
        
        engine = await get_feature_engine()
        
        # Add mock data for missing symbols
        for symbol in symbols:
            if symbol.upper() not in engine.price_history:
                await _add_mock_price_data(engine, symbol.upper())
        
        # Get signals for all symbols
        results = await engine.batch_compute_features([s.upper() for s in symbols])
        
        signals = []
        for symbol, result in results.items():
            if result.confidence >= min_confidence:
                signals.append({
                    "symbol": result.symbol,
                    "signal": result.signal,
                    "confidence": result.confidence,
                    "recommendation": _get_recommendation(result.signal, result.confidence),
                    "timestamp": result.timestamp.isoformat()
                })
        
        # Sort by confidence (highest first)
        signals.sort(key=lambda x: x["confidence"], reverse=True)
        
        return {
            "signals": signals,
            "total_signals": len(signals),
            "min_confidence": min_confidence,
            "timestamp": datetime.now().isoformat(),
            "market_sentiment": _calculate_market_sentiment(signals)
        }
        
    except Exception as e:
        logger.error(f"Market signals error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get market signals: {e}")

@router.get("/statistics")
async def get_feature_statistics():
    """
    Get feature engine statistics and health info
    """
    try:
        engine = await get_feature_engine()
        stats = engine.get_feature_statistics()
        
        return {
            "engine_status": "running" if engine.running else "stopped",
            "statistics": stats,
            "timestamp": datetime.now().isoformat(),
            "uptime_info": {
                "symbols_tracked": stats["symbols_tracked"],
                "total_data_points": stats["total_price_points"],
                "cached_features": stats["cached_features"]
            }
        }
        
    except Exception as e:
        logger.error(f"Feature statistics error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get statistics: {e}")

@router.post("/update-price/{symbol}")
async def update_price_data(
    symbol: str,
    ohlcv_data: Dict
):
    """
    Update price data for a symbol (for real-time feature computation)
    """
    try:
        engine = await get_feature_engine()
        
        # Validate OHLCV data
        required_fields = ['open', 'high', 'low', 'close', 'volume']
        for field in required_fields:
            if field not in ohlcv_data:
                raise HTTPException(status_code=400, detail=f"Missing required field: {field}")
        
        # Update price data
        engine.update_price_data(symbol.upper(), ohlcv_data)
        
        # Trigger feature computation
        result = await engine.compute_features(symbol.upper())
        
        response = {
            "symbol": symbol.upper(),
            "status": "updated",
            "timestamp": datetime.now().isoformat()
        }
        
        if result:
            response["features_computed"] = True
            response["signal"] = result.signal
            response["confidence"] = result.confidence
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Price update error for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to update price data: {e}")

# Helper functions

async def _add_mock_price_data(engine: FeatureEngine, symbol: str):
    """Add mock price data for testing"""
    import random
    
    base_prices = {
        "BTCUSDT": 45000,
        "ETHUSDT": 3000,
        "ADAUSDT": 1.2,
        "DOTUSDT": 25.5,
        "LINKUSDT": 18.7
    }
    
    base_price = base_prices.get(symbol, 100)
    
    # Generate 50 mock data points
    for i in range(50):
        price_variation = random.uniform(-0.02, 0.02)
        current_price = base_price * (1 + price_variation + (i * 0.001))  # Slight upward trend
        
        ohlcv = {
            'open': current_price * 0.999,
            'high': current_price * 1.005,
            'low': current_price * 0.995,
            'close': current_price,
            'volume': random.uniform(500, 2000)
        }
        
        engine.update_price_data(symbol, ohlcv)

def _get_recommendation(signal: str, confidence: float) -> str:
    """Convert signal and confidence to recommendation"""
    if confidence < 0.5:
        return "LOW_CONFIDENCE"
    elif confidence < 0.7:
        strength = "WEAK"
    elif confidence < 0.85:
        strength = "MODERATE"
    else:
        strength = "STRONG"
    
    if signal == "buy":
        return f"{strength}_BUY"
    elif signal == "sell":
        return f"{strength}_SELL"
    else:
        return "HOLD"

def _calculate_market_sentiment(signals: List[Dict]) -> str:
    """Calculate overall market sentiment"""
    if not signals:
        return "NEUTRAL"
    
    buy_signals = sum(1 for s in signals if s["signal"] == "buy")
    sell_signals = sum(1 for s in signals if s["signal"] == "sell")
    total_signals = len(signals)
    
    buy_ratio = buy_signals / total_signals
    sell_ratio = sell_signals / total_signals
    
    if buy_ratio > 0.6:
        return "BULLISH"
    elif sell_ratio > 0.6:
        return "BEARISH"
    elif buy_ratio > sell_ratio:
        return "SLIGHTLY_BULLISH"
    elif sell_ratio > buy_ratio:
        return "SLIGHTLY_BEARISH"
    else:
        return "NEUTRAL"
