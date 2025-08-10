"""
ML Prediction API Routes
Machine learning model predictions and analysis endpoints
"""

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import logging

from app.services.ml_predictor import MLModelPredictor, PredictionResult
from app.services.feature_engine import FeatureEngine

logger = logging.getLogger("longorshort.api.predictions")

router = APIRouter()

# Global instances
ml_predictor = None
feature_engine = None

async def get_ml_predictor() -> MLModelPredictor:
    """Get or create ML predictor instance"""
    global ml_predictor, feature_engine
    
    if ml_predictor is None:
        # Import feature engine getter from features route
        from app.api.routes.features import get_feature_engine
        
        # Get shared feature engine instance
        feature_engine = await get_feature_engine()
        
        # Initialize ML predictor
        ml_predictor = MLModelPredictor(feature_engine=feature_engine)
        await ml_predictor.initialize()
    
    return ml_predictor

@router.get("/predict/{symbol}")
async def predict_symbol(
    symbol: str,
    include_features: bool = Query(default=False, description="Include feature details in response")
):
    """
    Get ML prediction for a specific symbol
    """
    try:
        predictor = await get_ml_predictor()
        
        # Make prediction
        result = await predictor.predict(symbol.upper())
        
        if not result:
            raise HTTPException(status_code=404, detail=f"Could not generate prediction for {symbol}")
        
        response = {
            "symbol": result.symbol,
            "prediction": result.prediction_label,
            "confidence": result.probability,
            "confidence_level": result.confidence_level,
            "timestamp": result.timestamp.isoformat(),
            "model_version": result.model_version,
            "recommendation": _get_recommendation(result)
        }
        
        if include_features:
            response["features_used"] = result.features_used
            response["feature_count"] = len(result.features_used)
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Prediction error for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {e}")

@router.post("/batch-predict")
async def batch_predict(
    symbols: List[str],
    min_confidence: float = Query(default=0.6, ge=0.0, le=1.0, description="Minimum confidence level")
):
    """
    Get ML predictions for multiple symbols
    """
    try:
        predictor = await get_ml_predictor()
        
        # Make batch predictions
        results = await predictor.batch_predict([s.upper() for s in symbols])
        
        if not results:
            raise HTTPException(status_code=404, detail="No predictions could be generated")
        
        # Filter by confidence and format response
        predictions = []
        for symbol, result in results.items():
            if result.probability >= min_confidence:
                predictions.append({
                    "symbol": result.symbol,
                    "prediction": result.prediction_label,
                    "confidence": result.probability,
                    "confidence_level": result.confidence_level,
                    "recommendation": _get_recommendation(result),
                    "timestamp": result.timestamp.isoformat()
                })
        
        # Sort by confidence (highest first)
        predictions.sort(key=lambda x: x["confidence"], reverse=True)
        
        return {
            "predictions": predictions,
            "total_predictions": len(predictions),
            "requested_symbols": len(symbols),
            "min_confidence": min_confidence,
            "timestamp": datetime.now().isoformat(),
            "model_version": next(iter(results.values())).model_version if results else "unknown"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Batch prediction error: {e}")
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {e}")

@router.get("/market-predictions")
async def get_market_predictions(
    symbols: Optional[List[str]] = Query(default=None, description="Symbols to analyze"),
    min_confidence: float = Query(default=0.65, ge=0.0, le=1.0, description="Minimum confidence level"),
    include_analysis: bool = Query(default=True, description="Include market analysis")
):
    """
    Get market-wide ML predictions and analysis
    """
    try:
        # Default symbols if none provided
        if not symbols:
            symbols = ["BTCUSDT", "ETHUSDT", "ADAUSDT", "DOTUSDT", "LINKUSDT"]
        
        predictor = await get_ml_predictor()
        
        # Get predictions
        results = await predictor.batch_predict([s.upper() for s in symbols])
        
        if not results:
            raise HTTPException(status_code=404, detail="No market predictions available")
        
        # Process results
        predictions = []
        long_predictions = 0
        short_predictions = 0
        high_confidence_count = 0
        
        for symbol, result in results.items():
            if result.probability >= min_confidence:
                pred_data = {
                    "symbol": result.symbol,
                    "prediction": result.prediction_label,
                    "confidence": result.probability,
                    "confidence_level": result.confidence_level,
                    "recommendation": _get_recommendation(result),
                    "timestamp": result.timestamp.isoformat()
                }
                predictions.append(pred_data)
                
                # Count predictions for analysis
                if result.prediction_label == "LONG":
                    long_predictions += 1
                else:
                    short_predictions += 1
                
                if result.confidence_level == "HIGH":
                    high_confidence_count += 1
        
        # Sort by confidence
        predictions.sort(key=lambda x: x["confidence"], reverse=True)
        
        response = {
            "predictions": predictions,
            "total_predictions": len(predictions),
            "min_confidence": min_confidence,
            "timestamp": datetime.now().isoformat()
        }
        
        # Add market analysis if requested
        if include_analysis:
            total_predictions = len(predictions)
            
            response["market_analysis"] = {
                "total_signals": total_predictions,
                "long_signals": long_predictions,
                "short_signals": short_predictions,
                "high_confidence_signals": high_confidence_count,
                "long_percentage": (long_predictions / total_predictions * 100) if total_predictions > 0 else 0,
                "short_percentage": (short_predictions / total_predictions * 100) if total_predictions > 0 else 0,
                "market_sentiment": _calculate_market_sentiment(long_predictions, short_predictions, total_predictions),
                "confidence_distribution": _get_confidence_distribution(predictions)
            }
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Market predictions error: {e}")
        raise HTTPException(status_code=500, detail=f"Market predictions failed: {e}")

@router.get("/model-info")
async def get_model_info():
    """
    Get information about the loaded ML model
    """
    try:
        predictor = await get_ml_predictor()
        model_info = await predictor.get_model_info()
        
        return {
            "model_info": model_info,
            "timestamp": datetime.now().isoformat(),
            "status": "loaded" if model_info["model_loaded"] else "not_loaded"
        }
        
    except Exception as e:
        logger.error(f"Model info error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get model info: {e}")

@router.get("/validate-pipeline")
async def validate_prediction_pipeline(
    symbol: str = Query(default="BTCUSDT", description="Symbol to test pipeline with")
):
    """
    Validate the entire ML prediction pipeline
    """
    try:
        predictor = await get_ml_predictor()
        validation_results = await predictor.validate_prediction_pipeline(symbol.upper())
        
        return validation_results
        
    except Exception as e:
        logger.error(f"Pipeline validation error: {e}")
        raise HTTPException(status_code=500, detail=f"Pipeline validation failed: {e}")

@router.get("/feature-importance")
async def get_feature_importance():
    """
    Get feature importance from the ML model
    """
    try:
        predictor = await get_ml_predictor()
        model_info = await predictor.get_model_info()
        
        if not model_info.get("feature_importance_available", False):
            raise HTTPException(status_code=404, detail="Feature importance not available for this model")
        
        return {
            "feature_importance": model_info.get("top_features", []),
            "model_type": model_info.get("model_type", "unknown"),
            "total_features": model_info.get("selected_features_count", 0),
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Feature importance error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get feature importance: {e}")

@router.get("/prediction-history/{symbol}")
async def get_prediction_history(
    symbol: str,
    hours: int = Query(default=24, ge=1, le=168, description="Hours of history to retrieve")
):
    """
    Get prediction history for a symbol (mock implementation)
    """
    try:
        # This is a mock implementation
        # In a real system, you would store predictions in database
        
        end_time = datetime.now()
        start_time = end_time - timedelta(hours=hours)
        
        # Generate mock historical predictions
        mock_history = []
        current_time = start_time
        
        while current_time <= end_time:
            # Mock prediction data
            import random
            prediction = "LONG" if random.random() > 0.5 else "SHORT"
            confidence = random.uniform(0.5, 0.95)
            
            mock_history.append({
                "timestamp": current_time.isoformat(),
                "prediction": prediction,
                "confidence": confidence,
                "confidence_level": "HIGH" if confidence >= 0.8 else "MEDIUM" if confidence >= 0.65 else "LOW"
            })
            
            current_time += timedelta(hours=1)
        
        return {
            "symbol": symbol.upper(),
            "history": mock_history,
            "period_hours": hours,
            "total_predictions": len(mock_history),
            "timestamp": datetime.now().isoformat(),
            "note": "This is mock data. Implement database storage for real history."
        }
        
    except Exception as e:
        logger.error(f"Prediction history error for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get prediction history: {e}")

# Helper functions

def _get_recommendation(result: PredictionResult) -> str:
    """Convert prediction result to trading recommendation"""
    confidence_prefix = result.confidence_level
    
    if result.prediction_label == "LONG":
        action = "BUY"
    else:
        action = "SELL"
    
    return f"{confidence_prefix}_{action}"

def _calculate_market_sentiment(long_count: int, short_count: int, total_count: int) -> str:
    """Calculate overall market sentiment"""
    if total_count == 0:
        return "NEUTRAL"
    
    long_ratio = long_count / total_count
    
    if long_ratio >= 0.7:
        return "STRONGLY_BULLISH"
    elif long_ratio >= 0.6:
        return "BULLISH"
    elif long_ratio >= 0.4:
        return "NEUTRAL"
    elif long_ratio >= 0.3:
        return "BEARISH"
    else:
        return "STRONGLY_BEARISH"

def _get_confidence_distribution(predictions: List[Dict]) -> Dict:
    """Get distribution of confidence levels"""
    high_count = sum(1 for p in predictions if p["confidence_level"] == "HIGH")
    medium_count = sum(1 for p in predictions if p["confidence_level"] == "MEDIUM")
    low_count = sum(1 for p in predictions if p["confidence_level"] == "LOW")
    total = len(predictions)
    
    return {
        "high_confidence": {
            "count": high_count,
            "percentage": (high_count / total * 100) if total > 0 else 0
        },
        "medium_confidence": {
            "count": medium_count,
            "percentage": (medium_count / total * 100) if total > 0 else 0
        },
        "low_confidence": {
            "count": low_count,
            "percentage": (low_count / total * 100) if total > 0 else 0
        }
    }
