#!/usr/bin/env python3
"""
Gelişmiş Bitcoin Alım-Satım Tahmin Sistemi - Ana Pipeline
Bu script tüm gelişmiş özellikleri entegre eder ve kullanıcıya seçenek sunar.
"""

import os
import sys
import argparse
from pathlib import Path

# Src klasörünü path'e ekle
sys.path.append('src')

def check_dependencies():
    """
    Gerekli kütüphaneleri kontrol et
    """
    required_packages = {
        'pandas': 'pandas',
        'numpy': 'numpy', 
        'sklearn': 'scikit-learn',
        'xgboost': 'xgboost',
        'joblib': 'joblib'
    }
    
    optional_packages = {
        'tensorflow': 'tensorflow',
        'optuna': 'optuna'
    }
    
    missing_required = []
    missing_optional = []
    
    for package, pip_name in required_packages.items():
        try:
            __import__(package)
        except ImportError:
            missing_required.append(pip_name)
    
    for package, pip_name in optional_packages.items():
        try:
            __import__(package)
        except ImportError:
            missing_optional.append(pip_name)
    
    if missing_required:
        print(f"❌ Eksik gerekli paketler: {', '.join(missing_required)}")
        print(f"Yüklemek için: pip install {' '.join(missing_required)}")
        return False
    
    if missing_optional:
        print(f"⚠️  Eksik opsiyonel paketler: {', '.join(missing_optional)}")
        print(f"Deep learning için: pip install {' '.join(missing_optional)}")
    
    print("✅ Temel bağımlılıklar mevcut")
    return True

def run_data_pipeline():
    """
    Veri toplama ve işleme pipeline'ı
    """
    print("\n" + "="*60)
    print("📊 VERİ PIPELINE'I BAŞLATILIYOR")
    print("="*60)
    
    # Veri toplama
    print("\n1️⃣  Veri toplama...")
    if not os.path.exists('data/raw/BTC_USDT_1h_2023-01-01.csv'):
        print("🔄 Ham veri indiriliyor...")
        from data_ingestion import fetch_ohlcv
        fetch_ohlcv(symbol='BTC/USDT', timeframe='1h', start_date='2023-01-01')
    else:
        print("✅ Ham veri mevcut")
    
    # Feature engineering
    print("\n2️⃣  Feature engineering...")
    if not os.path.exists('data/processed/BTC_USDT_1h_2023-01-01_features.csv'):
        print("🔄 Feature'lar oluşturuluyor...")
        from feature_engineering import create_features
        raw_path = 'data/raw/BTC_USDT_1h_2023-01-01.csv'
        processed_path = 'data/processed/BTC_USDT_1h_2023-01-01_features.csv'
        create_features(raw_path, processed_path)
    else:
        print("✅ Feature'lar mevcut")

def run_model_training(model_type='advanced_xgb'):
    """
    Model eğitimi
    """
    print("\n" + "="*60)
    print(f"🤖 MODEL EĞİTİMİ: {model_type.upper()}")
    print("="*60)
    
    if model_type == 'basic_xgb':
        print("🔄 Temel XGBoost eğitiliyor...")
        from model_training import train_model
        processed_dir = 'data/processed'
        models_dir = 'models'
        
        processed_files = [f for f in os.listdir(processed_dir) if f.endswith('_features.csv')]
        if processed_files:
            processed_path = os.path.join(processed_dir, processed_files[0])
            train_model(processed_path, models_dir)
        else:
            print("❌ Feature dosyası bulunamadı!")
            
    elif model_type == 'advanced_xgb':
        print("🔄 Gelişmiş XGBoost eğitiliyor...")
        from advanced_model_training import AdvancedModelTrainer
        
        trainer = AdvancedModelTrainer()
        processed_dir = 'data/processed'
        models_dir = 'models'
        
        processed_files = [f for f in os.listdir(processed_dir) if f.endswith('_features.csv')]
        if processed_files:
            processed_path = os.path.join(processed_dir, processed_files[0])
            results = trainer.train_advanced_model(
                processed_path, models_dir,
                feature_selection_method='rfe',
                k_features=15
            )
            print(f"✅ Eğitim tamamlandı! F1-Score: {results['validation_metrics']['f1']:.4f}")
        else:
            print("❌ Feature dosyası bulunamadı!")
            
    elif model_type == 'deep_learning':
        print("🔄 Deep Learning modelleri eğitiliyor...")
        try:
            from deep_learning_models import train_deep_learning_models
            processed_dir = 'data/processed'
            models_dir = 'models'
            
            processed_files = [f for f in os.listdir(processed_dir) if f.endswith('_features.csv')]
            if processed_files:
                processed_path = os.path.join(processed_dir, processed_files[0])
                results = train_deep_learning_models(processed_path, models_dir, sequence_length=24)
                if results:
                    print(f"✅ LSTM F1-Score: {results['lstm_results']['f1']:.4f}")
            else:
                print("❌ Feature dosyası bulunamadı!")
        except ImportError:
            print("❌ TensorFlow bulunamadı! pip install tensorflow")

def run_backtesting(backtest_type='advanced'):
    """
    Backtesting çalıştır
    """
    print("\n" + "="*60)
    print(f"📈 BACKTESTING: {backtest_type.upper()}")
    print("="*60)
    
    if backtest_type == 'basic':
        print("🔄 Temel backtesting...")
        from backtesting import run_backtest
        
        models_dir = 'models'
        processed_dir = 'data/processed'
        
        model_path = os.path.join(models_dir, 'xgb_model.joblib')
        scaler_path = os.path.join(models_dir, 'scaler.joblib')
        
        test_files = [f for f in os.listdir(processed_dir) if f.endswith('_test_set.csv')]
        if test_files:
            test_path = os.path.join(processed_dir, test_files[0])
            run_backtest(model_path, scaler_path, test_path)
        else:
            print("❌ Test dosyası bulunamadı!")
            
    elif backtest_type == 'advanced':
        print("🔄 Gelişmiş backtesting...")
        from advanced_backtesting import AdvancedBacktester
        
        models_dir = 'models'
        processed_dir = 'data/processed'
        
        # Gelişmiş modeli kullan
        model_path = os.path.join(models_dir, 'advanced_xgb_model.joblib')
        scaler_path = os.path.join(models_dir, 'advanced_scaler.joblib')
        
        if not os.path.exists(model_path):
            # Fallback: normal model
            model_path = os.path.join(models_dir, 'xgb_model.joblib')
            scaler_path = os.path.join(models_dir, 'scaler.joblib')
        
        # Test dosyası - advanced model varsa advanced test set kullan
        if os.path.exists(model_path) and 'advanced' in model_path:
            test_files = [f for f in os.listdir(processed_dir) if f.endswith('_advanced_test_set.csv')]
            if test_files:
                test_path = os.path.join(processed_dir, test_files[0])
                print(f"📂 Advanced test seti kullanılıyor: {test_files[0]}")
            else:
                test_files = [f for f in os.listdir(processed_dir) if f.endswith('_test_set.csv')]
                test_path = os.path.join(processed_dir, test_files[0])
                print(f"📂 Normal test seti kullanılıyor: {test_files[0]}")
        else:
            test_files = [f for f in os.listdir(processed_dir) if f.endswith('_test_set.csv')]
            test_path = os.path.join(processed_dir, test_files[0])
            print(f"📂 Normal test seti kullanılıyor: {test_files[0]}")
        
        if test_files:
            
            backtester = AdvancedBacktester(initial_capital=10000.0)
            results = backtester.run_advanced_backtest(
                model_path=model_path,
                scaler_path=scaler_path,
                test_data_path=test_path,
                stop_loss_pct=0.02,      # 2% stop-loss
                take_profit_pct=0.05,    # 5% take-profit
                max_hold_period=24,      # Max 24 saat
                confidence_threshold=0.6, # Min %60 confidence
                risk_per_trade=0.05      # İşlem başına %5 risk
            )
        else:
            print("❌ Test dosyası bulunamadı!")

def run_full_pipeline():
    """
    Tam pipeline çalıştır
    """
    print("🚀 TAM PIPELINE BAŞLATILIYOR...")
    
    # 1. Veri pipeline
    run_data_pipeline()
    
    # 2. Gelişmiş model eğitimi
    run_model_training('advanced_xgb')
    
    # 3. Gelişmiş backtesting
    run_backtesting('advanced')
    
    print("\n🎉 TÜM PIPELINE TAMAMLANDI!")

def main():
    """
    Ana fonksiyon - komut satırı argümanları
    """
    parser = argparse.ArgumentParser(description='Gelişmiş Bitcoin Tahmin Sistemi')
    
    parser.add_argument('--step', choices=[
        'data', 'train', 'backtest', 'full', 'compare'
    ], default='full', help='Çalıştırılacak adım')
    
    parser.add_argument('--model', choices=[
        'basic_xgb', 'advanced_xgb', 'deep_learning'
    ], default='advanced_xgb', help='Model türü')
    
    parser.add_argument('--backtest', choices=[
        'basic', 'advanced'
    ], default='advanced', help='Backtesting türü')
    
    args = parser.parse_args()
    
    # Başlık
    print("🌟" * 30)
    print("   GELİŞMİŞ BİTCOİN TAHMİN SİSTEMİ")
    print("🌟" * 30)
    
    # Bağımlılık kontrolü
    if not check_dependencies():
        return 1
    
    # Seçilen adım
    if args.step == 'data':
        run_data_pipeline()
    elif args.step == 'train':
        run_model_training(args.model)
    elif args.step == 'backtest':
        run_backtesting(args.backtest)
    elif args.step == 'compare':
        from deep_learning_models import compare_models
        processed_dir = 'data/processed'
        models_dir = 'models'
        processed_files = [f for f in os.listdir(processed_dir) if f.endswith('_features.csv')]
        if processed_files:
            processed_path = os.path.join(processed_dir, processed_files[0])
            compare_models(processed_path, models_dir)
    elif args.step == 'full':
        run_full_pipeline()
    
    return 0

if __name__ == '__main__':
    exit(main())
