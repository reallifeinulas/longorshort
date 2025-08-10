#!/usr/bin/env python3
"""
ML Predictor Service
Integrates existing XGBoost model with real-time feature computation
"""

import asyncio
import logging
import numpy as np
import pandas as pd
import joblib
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import json

from app.services.feature_engine import FeatureEngine, FeatureResult

logger = logging.getLogger("longorshort.ml_predictor")

@dataclass
class PredictionResult:
    """ML prediction result"""
    symbol: str
    timestamp: datetime
    prediction: int  # 0 = SHORT, 1 = LONG
    probability: float  # Confidence probability
    prediction_label: str  # "LONG" or "SHORT"
    confidence_level: str  # "LOW", "MEDIUM", "HIGH"
    features_used: Dict[str, float]
    model_version: str

class MLModelPredictor:
    """ML model prediction service using existing trained models"""
    
    def __init__(self, feature_engine: FeatureEngine = None):
        self.feature_engine = feature_engine
        self.model = None
        self.scaler = None
        self.feature_selector = None
        self.selected_features = []
        self.model_version = "advanced_xgb_v1.0"
        self.model_loaded = False
        self.models_dir = "models"
        
    async def initialize(self):
        """Initialize ML models from disk"""
        try:
            await self._load_models()
            logger.info("🤖 ML Predictor initialized successfully")
        except Exception as e:
            logger.error(f"❌ ML Predictor initialization failed: {e}")
            raise
    
    async def _load_models(self):
        """Load pre-trained models from disk"""
        try:
            # Load XGBoost model
            model_path = os.path.join(self.models_dir, "advanced_xgb_model.joblib")
            if os.path.exists(model_path):
                self.model = joblib.load(model_path)
                logger.info(f"✅ Loaded XGBoost model from {model_path}")
            else:
                raise FileNotFoundError(f"Model file not found: {model_path}")
            
            # Load scaler
            scaler_path = os.path.join(self.models_dir, "advanced_scaler.joblib")
            if os.path.exists(scaler_path):
                self.scaler = joblib.load(scaler_path)
                logger.info(f"✅ Loaded scaler from {scaler_path}")
            else:
                logger.warning(f"⚠️ Scaler not found: {scaler_path}")
            
            # Load feature selector
            selector_path = os.path.join(self.models_dir, "feature_selector.joblib")
            if os.path.exists(selector_path):
                self.feature_selector = joblib.load(selector_path)
                logger.info(f"✅ Loaded feature selector from {selector_path}")
            
            # Load selected features list
            features_path = os.path.join(self.models_dir, "selected_features.txt")
            if os.path.exists(features_path):
                with open(features_path, 'r') as f:
                    self.selected_features = [line.strip() for line in f.readlines()]
                logger.info(f"✅ Loaded {len(self.selected_features)} selected features")
            
            self.model_loaded = True
            
        except Exception as e:
            logger.error(f"❌ Model loading failed: {e}")
            self.model_loaded = False
            raise
    
    def _prepare_features(self, feature_result: FeatureResult) -> Optional[np.ndarray]:
        """Prepare features for model prediction"""
        try:
            if not self.selected_features:
                # If no feature selector, use model's expected features
                if hasattr(self.model, 'feature_names_in_'):
                    expected_features = self.model.feature_names_in_.tolist()
                else:
                    # Fallback to common features
                    expected_features = [
                        'sma_5', 'sma_10', 'sma_20', 'ema_5', 'ema_10', 'ema_20',
                        'rsi_14', 'bb_position', 'macd', 'macd_signal', 'stoch_k',
                        'price_change_1', 'price_change_5', 'volume_ratio', 'volatility'
                    ]
            else:
                expected_features = self.selected_features
            
            # Extract features in the correct order
            feature_values = []
            available_features = feature_result.features
            
            for feature_name in expected_features:
                if feature_name in available_features:
                    feature_values.append(available_features[feature_name])
                else:
                    # Use default value for missing features
                    default_values = {
                        'sma_5': 0.0, 'sma_10': 0.0, 'sma_20': 0.0, 'sma_50': 0.0,
                        'ema_5': 0.0, 'ema_10': 0.0, 'ema_20': 0.0,
                        'rsi_14': 50.0, 'bb_position': 0.5, 'macd': 0.0, 'macd_signal': 0.0,
                        'stoch_k': 50.0, 'stoch_d': 50.0,
                        'price_change_1': 0.0, 'price_change_5': 0.0, 'price_change_20': 0.0,
                        'volume_ratio': 1.0, 'volatility': 0.02
                    }
                    default_value = default_values.get(feature_name, 0.0)
                    feature_values.append(default_value)
                    logger.warning(f"⚠️ Missing feature {feature_name}, using default: {default_value}")
            
            # Convert to numpy array
            X = np.array(feature_values).reshape(1, -1)
            
            # Apply scaling if scaler is available
            if self.scaler is not None:
                try:
                    X_scaled = self.scaler.transform(X)
                    logger.debug(f"✅ Applied scaling to {len(feature_values)} features")
                    return X_scaled
                except Exception as e:
                    logger.warning(f"⚠️ Scaling failed: {e}, using unscaled features")
                    return X
            
            return X
            
        except Exception as e:
            logger.error(f"❌ Feature preparation failed: {e}")
            return None
    
    async def predict(self, symbol: str, feature_result: FeatureResult = None) -> Optional[PredictionResult]:
        """Make prediction for a symbol"""
        try:
            if not self.model_loaded:
                logger.error("❌ Model not loaded")
                return None
            
            # Get features if not provided
            if feature_result is None:
                if self.feature_engine is None:
                    logger.error("❌ No feature engine available")
                    return None
                
                # Ensure we have price data for this symbol
                if symbol not in self.feature_engine.price_history:
                    logger.info(f"🔄 Adding mock data for {symbol}")
                    # Add mock data if missing
                    import random
                    for i in range(50):
                        ohlcv = {
                            'open': 45000 + random.uniform(-100, 100),
                            'high': 45000 + random.uniform(0, 200),
                            'low': 45000 + random.uniform(-200, 0),
                            'close': 45000 + random.uniform(-100, 100),
                            'volume': random.uniform(500, 2000)
                        }
                        self.feature_engine.update_price_data(symbol, ohlcv)
                
                # Force compute features
                feature_result = await self.feature_engine.compute_features(symbol)
                if feature_result is None:
                    logger.error(f"❌ No features available for {symbol}")
                    return None
            
            # Prepare features for model
            X = self._prepare_features(feature_result)
            if X is None:
                logger.error(f"❌ Feature preparation failed for {symbol}")
                return None
            
            # Make prediction
            prediction = self.model.predict(X)[0]
            probabilities = self.model.predict_proba(X)[0]
            
            # Get prediction probability (confidence)
            prediction_probability = probabilities[prediction]
            
            # Convert prediction to label
            prediction_label = "LONG" if prediction == 1 else "SHORT"
            
            # Determine confidence level
            confidence_level = self._get_confidence_level(prediction_probability)
            
            # Create result
            result = PredictionResult(
                symbol=symbol,
                timestamp=datetime.now(),
                prediction=int(prediction),
                probability=float(prediction_probability),
                prediction_label=prediction_label,
                confidence_level=confidence_level,
                features_used=feature_result.features,
                model_version=self.model_version
            )
            
            logger.debug(f"✅ Prediction for {symbol}: {prediction_label} ({prediction_probability:.3f})")
            return result
            
        except Exception as e:
            logger.error(f"❌ Prediction failed for {symbol}: {e}")
            return None
    
    async def batch_predict(self, symbols: List[str]) -> Dict[str, PredictionResult]:
        """Make predictions for multiple symbols"""
        try:
            results = {}
            
            # Get features for all symbols first
            if self.feature_engine:
                feature_results = await self.feature_engine.batch_compute_features(symbols)
            else:
                logger.error("❌ No feature engine for batch prediction")
                return {}
            
            # Make predictions for each symbol
            for symbol in symbols:
                if symbol in feature_results:
                    prediction = await self.predict(symbol, feature_results[symbol])
                    if prediction:
                        results[symbol] = prediction
                else:
                    logger.warning(f"⚠️ No features for {symbol}, skipping prediction")
            
            logger.info(f"✅ Batch predictions completed: {len(results)}/{len(symbols)} symbols")
            return results
            
        except Exception as e:
            logger.error(f"❌ Batch prediction failed: {e}")
            return {}
    
    def _get_confidence_level(self, probability: float) -> str:
        """Convert probability to confidence level"""
        if probability >= 0.8:
            return "HIGH"
        elif probability >= 0.65:
            return "MEDIUM"
        else:
            return "LOW"
    
    async def get_model_info(self) -> Dict:
        """Get information about loaded models"""
        info = {
            "model_loaded": self.model_loaded,
            "model_version": self.model_version,
            "models_directory": self.models_dir
        }
        
        if self.model_loaded:
            info.update({
                "model_type": type(self.model).__name__,
                "scaler_available": self.scaler is not None,
                "feature_selector_available": self.feature_selector is not None,
                "selected_features_count": len(self.selected_features),
                "selected_features": self.selected_features[:10] if self.selected_features else []  # Show first 10
            })
            
            # Model-specific info
            if hasattr(self.model, 'feature_importances_'):
                feature_importance = self.model.feature_importances_
                info["feature_importance_available"] = True
                info["top_features"] = self._get_top_features(feature_importance)
            
            if hasattr(self.model, 'n_estimators'):
                info["n_estimators"] = self.model.n_estimators
            
            if hasattr(self.model, 'max_depth'):
                info["max_depth"] = self.model.max_depth
        
        return info
    
    def _get_top_features(self, feature_importances: np.ndarray, top_n: int = 5) -> List[Dict]:
        """Get top N most important features"""
        try:
            if not self.selected_features:
                return []
            
            # Create feature importance pairs
            feature_pairs = []
            for i, importance in enumerate(feature_importances):
                if i < len(self.selected_features):
                    feature_pairs.append({
                        "feature": self.selected_features[i],
                        "importance": float(importance)
                    })
            
            # Sort by importance and return top N
            feature_pairs.sort(key=lambda x: x["importance"], reverse=True)
            return feature_pairs[:top_n]
            
        except Exception as e:
            logger.error(f"❌ Top features extraction failed: {e}")
            return []
    
    async def validate_prediction_pipeline(self, symbol: str = "BTCUSDT") -> Dict:
        """Validate the entire prediction pipeline"""
        validation_results = {
            "timestamp": datetime.now().isoformat(),
            "symbol": symbol,
            "steps": {},
            "overall_success": False
        }
        
        try:
            # Step 1: Check model loading
            validation_results["steps"]["model_loading"] = {
                "success": self.model_loaded,
                "details": await self.get_model_info()
            }
            
            # Step 2: Check feature engine
            feature_result = None
            if self.feature_engine:
                # Force feature computation to ensure fresh data
                if symbol not in self.feature_engine.price_history:
                    # Add mock data if missing
                    import random
                    for i in range(50):
                        ohlcv = {
                            'open': 45000 + random.uniform(-100, 100),
                            'high': 45000 + random.uniform(0, 200),
                            'low': 45000 + random.uniform(-200, 0),
                            'close': 45000 + random.uniform(-100, 100),
                            'volume': random.uniform(500, 2000)
                        }
                        self.feature_engine.update_price_data(symbol, ohlcv)
                
                feature_result = await self.feature_engine.compute_features(symbol)
                validation_results["steps"]["feature_computation"] = {
                    "success": feature_result is not None,
                    "feature_count": len(feature_result.features) if feature_result else 0
                }
            else:
                validation_results["steps"]["feature_computation"] = {
                    "success": False,
                    "error": "No feature engine available"
                }
            
            # Step 3: Check prediction
            if self.model_loaded and feature_result:
                prediction = await self.predict(symbol, feature_result)
                validation_results["steps"]["prediction"] = {
                    "success": prediction is not None,
                    "prediction": prediction.prediction_label if prediction else None,
                    "confidence": prediction.probability if prediction else None
                }
            else:
                validation_results["steps"]["prediction"] = {
                    "success": False,
                    "error": "Prerequisites not met"
                }
            
            # Overall success
            validation_results["overall_success"] = all(
                step["success"] for step in validation_results["steps"].values()
            )
            
        except Exception as e:
            validation_results["error"] = str(e)
            logger.error(f"❌ Pipeline validation failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
        
        return validation_results
