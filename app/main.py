#!/usr/bin/env python3
"""
LongOrShort Trading API
FastAPI-based real-time trading system
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
import asyncio
import json
import logging
from datetime import datetime
from typing import List, Dict, Optional
import uvicorn
from contextlib import asynccontextmanager

# Local imports
from app.database.connection import DatabaseManager
from app.api.routes import trading, market_data, portfolio, health, features, predictions, configuration, monitoring, dashboard, exchange
from app.services.websocket_manager import WebSocketManager
from app.services.market_data_service import MarketDataService
from app.config.settings import get_settings
from app.middleware.security import SecurityMiddleware
from app.monitoring.middleware import PerformanceMonitoringMiddleware
from app.monitoring.metrics_collector import get_metrics_collector
from app.services.exchange_service import get_exchange_service
from app.utils.logger import setup_logger

# Global instances
db_manager = None
websocket_manager = None
market_data_service = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifecycle management
    """
    # Startup
    global db_manager, websocket_manager, market_data_service
    
    logger = logging.getLogger("longorshort")
    logger.info("🚀 Starting LongOrShort Trading API...")
    
    try:
        # Initialize database
        logger.info("📊 Initializing database connection...")
        db_manager = DatabaseManager()
        await db_manager.initialize()
        app.state.db = db_manager
        
        # Initialize WebSocket manager
        logger.info("🔌 Initializing WebSocket manager...")
        websocket_manager = WebSocketManager()
        app.state.websocket_manager = websocket_manager
        
        # Initialize market data service
        logger.info("📈 Starting market data service...")
        market_data_service = MarketDataService(db_manager, websocket_manager)
        await market_data_service.start()
        app.state.market_data_service = market_data_service
        
        # Initialize monitoring
        logger.info("📊 Starting monitoring system...")
        metrics_collector = get_metrics_collector()
        await metrics_collector.start_background_collection()
        app.state.metrics_collector = metrics_collector
        
        # Initialize exchange service
        logger.info("🏦 Starting exchange service...")
        exchange_service = get_exchange_service()
        await exchange_service.initialize()
        app.state.exchange_service = exchange_service
        
        logger.info("✅ LongOrShort API started successfully!")
        
    except Exception as e:
        logger.error(f"❌ Startup failed: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("🛑 Shutting down LongOrShort Trading API...")
    
    try:
        if market_data_service:
            await market_data_service.stop()
        
        if websocket_manager:
            await websocket_manager.disconnect_all()
        
        # Stop exchange service
        exchange_service = get_exchange_service()
        await exchange_service.close()
        
        # Stop monitoring
        metrics_collector = get_metrics_collector()
        await metrics_collector.stop_background_collection()
        
        if db_manager:
            await db_manager.close()
            
        logger.info("✅ Shutdown completed successfully!")
        
    except Exception as e:
        logger.error(f"❌ Shutdown error: {e}")

# Create FastAPI app
app = FastAPI(
    title="LongOrShort Trading API",
    description="Professional crypto trading system with real-time data",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Setup logging
setup_logger()
logger = logging.getLogger("longorshort")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Production'da kısıtlanmalı
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Performance monitoring middleware
app.add_middleware(PerformanceMonitoringMiddleware)

# Security middleware
app.add_middleware(SecurityMiddleware)

# Include routers
app.include_router(health.router, prefix="/api/v1/health", tags=["Health"])
app.include_router(market_data.router, prefix="/api/v1/market", tags=["Market Data"])
app.include_router(features.router, prefix="/api/v1/features", tags=["Technical Features"])
app.include_router(predictions.router, prefix="/api/v1/predictions", tags=["ML Predictions"])
app.include_router(trading.router, prefix="/api/v1/trading", tags=["Trading"])
app.include_router(portfolio.router, prefix="/api/v1/portfolio", tags=["Portfolio"])
app.include_router(configuration.router, prefix="/api/v1/config", tags=["Configuration"])
app.include_router(monitoring.router, prefix="/api/v1/monitoring", tags=["Monitoring"])
app.include_router(exchange.router, prefix="/api/v1/exchange", tags=["Exchange"])
app.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])

# Mount static files
app.mount("/dashboard/static", StaticFiles(directory="app/dashboard/static"), name="dashboard-static")

# Root endpoint
@app.get("/")
async def root():
    """
    API health check and welcome message
    """
    return {
        "message": "LongOrShort Trading API",
        "version": "1.0.0",
        "status": "running",
        "timestamp": datetime.utcnow().isoformat(),
        "docs": "/docs"
    }

# WebSocket endpoint for real-time data
@app.websocket("/ws/market-data/{symbol}")
async def websocket_market_data(websocket: WebSocket, symbol: str):
    """
    Real-time market data WebSocket endpoint
    """
    await app.state.websocket_manager.connect(websocket, f"market_data_{symbol}")
    
    try:
        while True:
            # Keep connection alive and handle client messages
            data = await websocket.receive_text()
            message = json.loads(data)
            
            # Handle client requests (subscribe/unsubscribe)
            if message.get("action") == "subscribe":
                symbols = message.get("symbols", [symbol])
                await app.state.market_data_service.subscribe_symbols(symbols)
                
            elif message.get("action") == "unsubscribe":
                symbols = message.get("symbols", [symbol])
                await app.state.market_data_service.unsubscribe_symbols(symbols)
                
    except WebSocketDisconnect:
        await app.state.websocket_manager.disconnect(websocket, f"market_data_{symbol}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await app.state.websocket_manager.disconnect(websocket, f"market_data_{symbol}")

# WebSocket endpoint for trading signals
@app.websocket("/ws/trading-signals")
async def websocket_trading_signals(websocket: WebSocket):
    """
    Real-time trading signals WebSocket endpoint
    """
    await app.state.websocket_manager.connect(websocket, "trading_signals")
    
    try:
        while True:
            # Send real-time trading signals
            await asyncio.sleep(1)  # Heartbeat
            
    except WebSocketDisconnect:
        await app.state.websocket_manager.disconnect(websocket, "trading_signals")
    except Exception as e:
        logger.error(f"Trading signals WebSocket error: {e}")
        await app.state.websocket_manager.disconnect(websocket, "trading_signals")

# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """
    Custom HTTP exception handler
    """
    logger.error(f"HTTP error: {exc.status_code} - {exc.detail}")
    return {
        "error": exc.detail,
        "status_code": exc.status_code,
        "timestamp": datetime.utcnow().isoformat()
    }

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """
    General exception handler
    """
    logger.error(f"Unhandled error: {exc}")
    return {
        "error": "Internal server error",
        "status_code": 500,
        "timestamp": datetime.utcnow().isoformat()
    }

if __name__ == "__main__":
    settings = get_settings()
    
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level="info"
    )
