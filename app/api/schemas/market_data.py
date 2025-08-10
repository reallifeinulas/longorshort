"""
Market Data API Schemas
Pydantic models for market data endpoints
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional, Dict, Any

class OHLCV(BaseModel):
    """OHLCV candlestick data"""
    timestamp: datetime
    open: float = Field(..., description="Opening price")
    high: float = Field(..., description="Highest price")
    low: float = Field(..., description="Lowest price")
    close: float = Field(..., description="Closing price")
    volume: float = Field(..., description="Trading volume")

class TickerData(BaseModel):
    """Real-time ticker data"""
    symbol: str
    price: float
    change: float
    change_percent: float
    volume: float
    timestamp: datetime

class MarketDataResponse(BaseModel):
    """Market data API response"""
    symbol: str
    data: Dict[str, Any]
    source: str
    timestamp: datetime

class HistoricalDataRequest(BaseModel):
    """Historical data request"""
    symbol: str
    interval: str = Field(default="1h", description="Time interval")
    limit: int = Field(default=100, ge=1, le=1000)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

class HistoricalDataResponse(BaseModel):
    """Historical data response"""
    symbol: str
    interval: str
    data: List[OHLCV]
    count: int
    timestamp: datetime

class SubscriptionRequest(BaseModel):
    """WebSocket subscription request"""
    action: str = Field(..., description="subscribe or unsubscribe")
    symbols: List[str] = Field(..., description="List of symbols")

class SubscriptionResponse(BaseModel):
    """WebSocket subscription response"""
    message: str
    symbol: str
    timestamp: datetime
