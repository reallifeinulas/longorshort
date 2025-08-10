#!/usr/bin/env python3
"""
Feature Engine Service
Real-time technical indicator and feature computation
"""

import asyncio
import logging
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import json
from dataclasses import dataclass

logger = logging.getLogger("longorshort.feature_engine")

@dataclass
class FeatureResult:
    """Feature computation result"""
    symbol: str
    timestamp: datetime
    features: Dict[str, float]
    confidence: float
    signal: Optional[str] = None

class TechnicalIndicators:
    """Technical indicator calculations"""
    
    @staticmethod
    def sma(prices: List[float], period: int) -> float:
        """Simple Moving Average"""
        if len(prices) < period:
            return np.nan
        return np.mean(prices[-period:])
    
    @staticmethod
    def ema(prices: List[float], period: int) -> float:
        """Exponential Moving Average"""
        if len(prices) < period:
            return np.nan
        
        df = pd.Series(prices)
        return df.ewm(span=period).mean().iloc[-1]
    
    @staticmethod
    def rsi(prices: List[float], period: int = 14) -> float:
        """Relative Strength Index"""
        if len(prices) < period + 1:
            return 50.0  # Neutral RSI
        
        deltas = np.diff(prices)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        
        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))
    
    @staticmethod
    def bollinger_bands(prices: List[float], period: int = 20, std_dev: int = 2) -> Tuple[float, float, float]:
        """Bollinger Bands (upper, middle, lower)"""
        if len(prices) < period:
            price = prices[-1] if prices else 0
            return price, price, price
        
        sma = np.mean(prices[-period:])
        std = np.std(prices[-period:])
        
        upper = sma + (std_dev * std)
        lower = sma - (std_dev * std)
        
        return upper, sma, lower
    
    @staticmethod
    def macd(prices: List[float], fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[float, float, float]:
        """MACD (MACD, Signal, Histogram)"""
        if len(prices) < slow:
            return 0.0, 0.0, 0.0
        
        df = pd.Series(prices)
        ema_fast = df.ewm(span=fast).mean()
        ema_slow = df.ewm(span=slow).mean()
        
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal).mean()
        histogram = macd_line - signal_line
        
        return macd_line.iloc[-1], signal_line.iloc[-1], histogram.iloc[-1]
    
    @staticmethod
    def stochastic(highs: List[float], lows: List[float], closes: List[float], k_period: int = 14) -> Tuple[float, float]:
        """Stochastic Oscillator (%K, %D)"""
        if len(highs) < k_period or len(lows) < k_period or len(closes) < k_period:
            return 50.0, 50.0
        
        highest_high = max(highs[-k_period:])
        lowest_low = min(lows[-k_period:])
        current_close = closes[-1]
        
        if highest_high == lowest_low:
            k_percent = 50.0
        else:
            k_percent = ((current_close - lowest_low) / (highest_high - lowest_low)) * 100
        
        # Simple %D as 3-period SMA of %K (simplified)
        d_percent = k_percent  # In real implementation, this would be SMA of %K
        
        return k_percent, d_percent

class FeatureEngine:
    """Real-time feature computation engine"""
    
    def __init__(self, db_manager=None, cache_manager=None):
        self.db_manager = db_manager
        self.cache_manager = cache_manager
        self.indicators = TechnicalIndicators()
        self.price_history = {}  # Symbol -> price data
        self.feature_cache = {}  # Symbol -> latest features
        self.running = False
        
    async def start(self):
        """Start feature computation engine"""
        self.running = True
        logger.info("🧠 Feature Engine started")
        
        # Start background feature computation
        asyncio.create_task(self._feature_computation_loop())
    
    async def stop(self):
        """Stop feature computation engine"""
        self.running = False
        logger.info("🛑 Feature Engine stopped")
    
    def update_price_data(self, symbol: str, ohlcv_data: Dict):
        """Update price history for a symbol"""
        if symbol not in self.price_history:
            self.price_history[symbol] = {
                'timestamps': [],
                'opens': [],
                'highs': [],
                'lows': [],
                'closes': [],
                'volumes': []
            }
        
        history = self.price_history[symbol]
        
        # Add new data point
        history['timestamps'].append(datetime.now())
        history['opens'].append(float(ohlcv_data.get('open', 0)))
        history['highs'].append(float(ohlcv_data.get('high', 0)))
        history['lows'].append(float(ohlcv_data.get('low', 0)))
        history['closes'].append(float(ohlcv_data.get('close', 0)))
        history['volumes'].append(float(ohlcv_data.get('volume', 0)))
        
        # Keep only last 200 data points for efficiency
        max_history = 200
        for key in history:
            if len(history[key]) > max_history:
                history[key] = history[key][-max_history:]
    
    async def compute_features(self, symbol: str) -> Optional[FeatureResult]:
        """Compute technical features for a symbol"""
        try:
            if symbol not in self.price_history:
                logger.warning(f"No price history for {symbol}")
                return None
            
            history = self.price_history[symbol]
            
            if len(history['closes']) < 20:  # Need minimum data
                logger.warning(f"Insufficient data for {symbol}: {len(history['closes'])} points")
                return None
            
            closes = history['closes']
            highs = history['highs']
            lows = history['lows']
            volumes = history['volumes']
            
            # Compute technical indicators
            features = {}
            
            # OHLCV Raw Features (for model compatibility)
            features['open'] = history['opens'][-1]
            features['high'] = history['highs'][-1]
            features['low'] = history['lows'][-1]
            features['close'] = history['closes'][-1]
            features['volume'] = history['volumes'][-1]
            
            # Moving Averages (model naming convention)
            features['SMA_20'] = self.indicators.sma(closes, 20)
            features['SMA_50'] = self.indicators.sma(closes, 50) if len(closes) >= 50 else np.nan
            features['EMA_20'] = self.indicators.ema(closes, 20)
            features['EMA_50'] = self.indicators.ema(closes, 50) if len(closes) >= 50 else np.nan
            
            # RSI (model naming convention)
            features['RSI_14'] = self.indicators.rsi(closes, 14)
            
            # Bollinger Bands (model naming convention)
            bb_upper, bb_middle, bb_lower = self.indicators.bollinger_bands(closes, 5, 2.0)  # Model uses 5-period
            features['BBU_5_2.0'] = bb_upper
            features['BBM_5_2.0'] = bb_middle
            features['BBL_5_2.0'] = bb_lower
            
            # MACD (model naming convention)
            macd_line, signal_line, histogram = self.indicators.macd(closes, 12, 26, 9)
            features['MACD_12_26_9'] = macd_line
            features['MACDs_12_26_9'] = signal_line
            
            # Remove extra features - only keep the 15 features the model expects
            # The model expects exactly these 15 features based on selected_features.txt
            
            # Filter out NaN values
            features = {k: v for k, v in features.items() if not np.isnan(v)}
            
            # Generate trading signal
            signal = self._generate_signal(features)
            confidence = self._calculate_confidence(features)
            
            result = FeatureResult(
                symbol=symbol,
                timestamp=datetime.now(),
                features=features,
                confidence=confidence,
                signal=signal
            )
            
            # Cache the result
            self.feature_cache[symbol] = result
            
            # Cache in Redis if available
            if self.cache_manager:
                cache_key = f"features:{symbol}:latest"
                cache_data = {
                    "features": features,
                    "signal": signal,
                    "confidence": confidence,
                    "timestamp": result.timestamp.isoformat()
                }
                await self.cache_manager.cache_set(cache_key, cache_data, expire=30)
            
            logger.debug(f"✅ Computed features for {symbol}: {len(features)} indicators")
            return result
            
        except Exception as e:
            logger.error(f"❌ Feature computation failed for {symbol}: {e}")
            return None
    
    def _generate_signal(self, features: Dict[str, float]) -> Optional[str]:
        """Generate trading signal based on features"""
        try:
            # Simple signal generation logic
            signals = []
            
            # RSI signals
            rsi = features.get('rsi_14', 50)
            if rsi < 30:
                signals.append('buy')  # Oversold
            elif rsi > 70:
                signals.append('sell')  # Overbought
            
            # MACD signals
            macd = features.get('macd', 0)
            macd_signal = features.get('macd_signal', 0)
            if macd > macd_signal and macd > 0:
                signals.append('buy')
            elif macd < macd_signal and macd < 0:
                signals.append('sell')
            
            # Moving average crossover
            sma_5 = features.get('sma_5', 0)
            sma_20 = features.get('sma_20', 0)
            if sma_5 > sma_20:
                signals.append('buy')
            elif sma_5 < sma_20:
                signals.append('sell')
            
            # Bollinger Bands
            bb_position = features.get('bb_position', 0.5)
            if bb_position < 0.1:
                signals.append('buy')  # Near lower band
            elif bb_position > 0.9:
                signals.append('sell')  # Near upper band
            
            # Consensus signal
            buy_signals = signals.count('buy')
            sell_signals = signals.count('sell')
            
            if buy_signals > sell_signals and buy_signals >= 2:
                return 'buy'
            elif sell_signals > buy_signals and sell_signals >= 2:
                return 'sell'
            else:
                return 'hold'
                
        except Exception as e:
            logger.error(f"Signal generation error: {e}")
            return 'hold'
    
    def _calculate_confidence(self, features: Dict[str, float]) -> float:
        """Calculate confidence score for the features"""
        try:
            confidence_factors = []
            
            # RSI confidence (higher when extreme)
            rsi = features.get('rsi_14', 50)
            rsi_confidence = min(abs(rsi - 50) / 50, 1.0)
            confidence_factors.append(rsi_confidence)
            
            # MACD confidence
            macd = abs(features.get('macd', 0))
            macd_confidence = min(macd / 100, 1.0)  # Normalize
            confidence_factors.append(macd_confidence)
            
            # Bollinger Bands confidence
            bb_position = features.get('bb_position', 0.5)
            bb_confidence = max(abs(bb_position - 0.5) * 2, 0.1)
            confidence_factors.append(bb_confidence)
            
            # Volume confidence
            volume_ratio = features.get('volume_ratio', 1.0)
            volume_confidence = min(volume_ratio / 2, 1.0)
            confidence_factors.append(volume_confidence)
            
            # Average confidence
            return np.mean(confidence_factors)
            
        except Exception as e:
            logger.error(f"Confidence calculation error: {e}")
            return 0.5
    
    async def get_latest_features(self, symbol: str) -> Optional[FeatureResult]:
        """Get latest computed features for a symbol"""
        # Check cache first
        if symbol in self.feature_cache:
            return self.feature_cache[symbol]
        
        # Compute if not cached
        return await self.compute_features(symbol)
    
    async def _feature_computation_loop(self):
        """Background loop for periodic feature computation"""
        while self.running:
            try:
                # Compute features for all symbols with price history
                for symbol in list(self.price_history.keys()):
                    await self.compute_features(symbol)
                
                # Wait before next computation cycle
                await asyncio.sleep(5)  # Compute every 5 seconds
                
            except Exception as e:
                logger.error(f"Feature computation loop error: {e}")
                await asyncio.sleep(10)  # Wait longer on error
    
    async def batch_compute_features(self, symbols: List[str]) -> Dict[str, FeatureResult]:
        """Compute features for multiple symbols"""
        results = {}
        
        tasks = []
        for symbol in symbols:
            task = asyncio.create_task(self.compute_features(symbol))
            tasks.append((symbol, task))
        
        for symbol, task in tasks:
            try:
                result = await task
                if result:
                    results[symbol] = result
            except Exception as e:
                logger.error(f"Batch feature computation failed for {symbol}: {e}")
        
        return results
    
    def get_feature_statistics(self) -> Dict:
        """Get feature engine statistics"""
        return {
            "symbols_tracked": len(self.price_history),
            "cached_features": len(self.feature_cache),
            "running": self.running,
            "total_price_points": sum(len(history['closes']) for history in self.price_history.values()),
            "symbols": list(self.price_history.keys())
        }
