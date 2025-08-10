#!/usr/bin/env python3
"""
Derinlemesine Sistem Teşhisi
Edge case'ler ve gizli sorunları ortaya çıkarır
"""

import os
import sys
import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

sys.path.append('src')

class DeepDiagnostics:
    """
    Derinlemesine sistem teşhisi
    """
    
    def __init__(self):
        self.diagnostics = []
        
    def log_diagnostic(self, category, test_name, status, details):
        """Teşhis sonucu kaydet"""
        self.diagnostics.append({
            'category': category,
            'test_name': test_name,
            'status': status,  # PASS, FAIL, WARNING
            'details': details
        })
        
    def test_data_consistency(self):
        """Veri tutarlılığı testleri"""
        print("🔬 Veri tutarlılığı analiz ediliyor...")
        
        # Raw ve processed data karşılaştırması
        raw_path = 'data/raw/BTC_USDT_1h_2023-01-01.csv'
        processed_path = 'data/processed/BTC_USDT_1h_2023-01-01_features.csv'
        
        if os.path.exists(raw_path) and os.path.exists(processed_path):
            df_raw = pd.read_csv(raw_path)
            df_processed = pd.read_csv(processed_path)
            
            # Satır sayısı farkı
            row_diff = len(df_raw) - len(df_processed)
            if row_diff > len(df_raw) * 0.1:  # %10'dan fazla kayıp
                self.log_diagnostic('Data Consistency', 'Row Count Diff', 'WARNING',
                                  f"Çok fazla satır kaybı: {row_diff} ({row_diff/len(df_raw)*100:.1f}%)")
            else:
                self.log_diagnostic('Data Consistency', 'Row Count Diff', 'PASS',
                                  f"Makul satır kaybı: {row_diff} ({row_diff/len(df_raw)*100:.1f}%)")
                
            # Tarih aralığı kontrolü
            if 'datetime' in df_raw.columns and 'datetime' in df_processed.columns:
                raw_start = pd.to_datetime(df_raw['datetime']).min()
                raw_end = pd.to_datetime(df_raw['datetime']).max()
                proc_start = pd.to_datetime(df_processed['datetime']).min()
                proc_end = pd.to_datetime(df_processed['datetime']).max()
                
                if proc_start > raw_start or proc_end < raw_end:
                    self.log_diagnostic('Data Consistency', 'Date Range', 'WARNING',
                                      f"Tarih aralığı daralmış: {proc_start} - {proc_end}")
                else:
                    self.log_diagnostic('Data Consistency', 'Date Range', 'PASS',
                                      f"Tarih aralığı korunmuş: {proc_start} - {proc_end}")
        
    def test_feature_engineering_logic(self):
        """Feature engineering mantığı testi"""
        print("⚙️ Feature engineering mantığı test ediliyor...")
        
        processed_path = 'data/processed/BTC_USDT_1h_2023-01-01_features.csv'
        if os.path.exists(processed_path):
            df = pd.read_csv(processed_path)
            
            # Technical indicator değerleri makul mi?
            if 'RSI_14' in df.columns:
                rsi_values = df['RSI_14'].dropna()
                if (rsi_values < 0).any() or (rsi_values > 100).any():
                    self.log_diagnostic('Feature Logic', 'RSI Range', 'FAIL',
                                      f"RSI değerleri 0-100 aralığı dışında: {rsi_values.min()}-{rsi_values.max()}")
                else:
                    self.log_diagnostic('Feature Logic', 'RSI Range', 'PASS',
                                      f"RSI değerleri makul: {rsi_values.min():.2f}-{rsi_values.max():.2f}")
            
            # Bollinger Bands mantığı
            bb_cols = [col for col in df.columns if col.startswith('BB')]
            if len(bb_cols) >= 3:
                # BBL < BBM < BBU olmalı
                if 'BBL_5_2.0' in df.columns and 'BBM_5_2.0' in df.columns and 'BBU_5_2.0' in df.columns:
                    bb_check = df[['BBL_5_2.0', 'BBM_5_2.0', 'BBU_5_2.0']].dropna()
                    invalid_bb = ((bb_check['BBL_5_2.0'] > bb_check['BBM_5_2.0']) | 
                                 (bb_check['BBM_5_2.0'] > bb_check['BBU_5_2.0'])).sum()
                    
                    if invalid_bb > 0:
                        self.log_diagnostic('Feature Logic', 'Bollinger Bands Order', 'FAIL',
                                          f"Bollinger Bands sıralaması bozuk: {invalid_bb} satır")
                    else:
                        self.log_diagnostic('Feature Logic', 'Bollinger Bands Order', 'PASS',
                                          "Bollinger Bands sıralaması doğru")
            
            # Target variable mantığı
            if 'target' in df.columns:
                target_values = df['target'].value_counts()
                minority_class_ratio = target_values.min() / target_values.sum()
                
                if minority_class_ratio < 0.05:  # %5'ten az
                    self.log_diagnostic('Feature Logic', 'Target Balance', 'WARNING',
                                      f"Çok dengesiz target: {minority_class_ratio:.3f}")
                elif minority_class_ratio > 0.4:  # %40'tan fazla
                    self.log_diagnostic('Feature Logic', 'Target Balance', 'WARNING',
                                      f"Çok dengeli target (belki kolay?): {minority_class_ratio:.3f}")
                else:
                    self.log_diagnostic('Feature Logic', 'Target Balance', 'PASS',
                                      f"Makul target dengesi: {minority_class_ratio:.3f}")
    
    def test_model_robustness(self):
        """Model sağlamlığı testleri"""
        print("🧪 Model sağlamlığı test ediliyor...")
        
        try:
            import joblib
            from sklearn.preprocessing import StandardScaler
            
            model_path = 'models/advanced_xgb_model.joblib'
            if os.path.exists(model_path):
                model = joblib.load(model_path)
                
                # Extreme değerlerle test
                n_features = 15
                
                # Test 1: Normal değerler
                X_normal = np.random.randn(100, n_features)
                scaler = StandardScaler()
                X_normal_scaled = scaler.fit_transform(X_normal)
                
                try:
                    pred_normal = model.predict(X_normal_scaled)
                    self.log_diagnostic('Model Robustness', 'Normal Input', 'PASS',
                                      f"Normal değerlerle tahmin: {len(pred_normal)} sonuç")
                except Exception as e:
                    self.log_diagnostic('Model Robustness', 'Normal Input', 'FAIL',
                                      f"Normal değerlerle hata: {e}")
                
                # Test 2: Extreme değerler
                X_extreme = np.random.randn(10, n_features) * 100  # Very large values
                X_extreme_scaled = scaler.transform(X_extreme)
                
                try:
                    pred_extreme = model.predict(X_extreme_scaled)
                    self.log_diagnostic('Model Robustness', 'Extreme Input', 'PASS',
                                      f"Extreme değerlerle tahmin: {len(pred_extreme)} sonuç")
                except Exception as e:
                    self.log_diagnostic('Model Robustness', 'Extreme Input', 'FAIL',
                                      f"Extreme değerlerle hata: {e}")
                
                # Test 3: NaN değerler
                X_nan = X_normal_scaled.copy()
                X_nan[0, 0] = np.nan
                
                try:
                    pred_nan = model.predict(X_nan)
                    self.log_diagnostic('Model Robustness', 'NaN Input', 'WARNING',
                                      f"NaN değerlerle tahmin yapabildi: {len(pred_nan)} sonuç")
                except Exception as e:
                    self.log_diagnostic('Model Robustness', 'NaN Input', 'PASS',
                                      f"NaN değerlerle beklenen hata: {type(e).__name__}")
                
        except Exception as e:
            self.log_diagnostic('Model Robustness', 'Model Loading', 'FAIL',
                              f"Model yükleme hatası: {e}")
    
    def test_memory_performance(self):
        """Bellek ve performans testleri"""
        print("📊 Bellek ve performans test ediliyor...")
        
        import time
        import psutil
        
        # Bellek kullanımı
        memory_before = psutil.Process().memory_info().rss / 1024 / 1024  # MB
        
        try:
            # Büyük veri seti simülasyonu
            large_data = np.random.randn(10000, 50)
            
            # Model yükleme zamanı
            import joblib
            model_path = 'models/advanced_xgb_model.joblib'
            
            if os.path.exists(model_path):
                start_time = time.time()
                model = joblib.load(model_path)
                load_time = time.time() - start_time
                
                if load_time > 5.0:  # 5 saniyeden fazla
                    self.log_diagnostic('Performance', 'Model Load Time', 'WARNING',
                                      f"Yavaş model yükleme: {load_time:.2f} saniye")
                else:
                    self.log_diagnostic('Performance', 'Model Load Time', 'PASS',
                                      f"Hızlı model yükleme: {load_time:.2f} saniye")
                
                # Tahmin zamanı
                from sklearn.preprocessing import StandardScaler
                scaler = StandardScaler()
                X_scaled = scaler.fit_transform(large_data[:1000, :15])
                
                start_time = time.time()
                predictions = model.predict(X_scaled)
                predict_time = time.time() - start_time
                
                throughput = len(predictions) / predict_time
                if throughput < 100:  # 100 tahmin/saniye'den az
                    self.log_diagnostic('Performance', 'Prediction Speed', 'WARNING',
                                      f"Yavaş tahmin: {throughput:.1f} tahmin/saniye")
                else:
                    self.log_diagnostic('Performance', 'Prediction Speed', 'PASS',
                                      f"Hızlı tahmin: {throughput:.1f} tahmin/saniye")
        
        except Exception as e:
            self.log_diagnostic('Performance', 'Performance Test', 'FAIL',
                              f"Performans testi hatası: {e}")
        
        # Bellek kullanımı
        memory_after = psutil.Process().memory_info().rss / 1024 / 1024  # MB
        memory_diff = memory_after - memory_before
        
        if memory_diff > 500:  # 500MB'dan fazla
            self.log_diagnostic('Performance', 'Memory Usage', 'WARNING',
                              f"Yüksek bellek kullanımı: {memory_diff:.1f} MB")
        else:
            self.log_diagnostic('Performance', 'Memory Usage', 'PASS',
                              f"Makul bellek kullanımı: {memory_diff:.1f} MB")
    
    def test_backtesting_edge_cases(self):
        """Backtesting edge case testleri"""
        print("🎯 Backtesting edge case'ler test ediliyor...")
        
        try:
            from advanced_backtesting import AdvancedBacktester
            
            # Test 1: Çok küçük sermaye
            backtester_small = AdvancedBacktester(initial_capital=1.0)
            self.log_diagnostic('Backtesting', 'Small Capital', 'PASS',
                              "Küçük sermaye ile backtester oluşturuldu")
            
            # Test 2: Çok yüksek işlem maliyeti
            backtester_high_cost = AdvancedBacktester(initial_capital=10000.0, transaction_cost=0.1)
            self.log_diagnostic('Backtesting', 'High Transaction Cost', 'PASS',
                              "Yüksek işlem maliyeti ile backtester oluşturuldu")
            
            # Test 3: Pozisyon boyutlandırma edge case'leri
            # Çok yüksek confidence
            pos_size_high = backtester_small.calculate_position_size(signal_confidence=0.99)
            
            # Çok düşük confidence
            pos_size_low = backtester_small.calculate_position_size(signal_confidence=0.1)
            
            if pos_size_high > pos_size_low:
                self.log_diagnostic('Backtesting', 'Position Sizing Logic', 'PASS',
                                  f"Confidence bazlı pozisyon boyutlandırma çalışıyor: {pos_size_high:.2f} > {pos_size_low:.2f}")
            else:
                self.log_diagnostic('Backtesting', 'Position Sizing Logic', 'FAIL',
                                  f"Confidence bazlı pozisyon boyutlandırma çalışmıyor: {pos_size_high:.2f} <= {pos_size_low:.2f}")
                
        except Exception as e:
            self.log_diagnostic('Backtesting', 'Edge Case Testing', 'FAIL',
                              f"Backtesting edge case testi hatası: {e}")
    
    def test_pipeline_stress(self):
        """Pipeline stres testi"""
        print("💪 Pipeline stres testi...")
        
        try:
            # Birden fazla pipeline çağrısı
            for i in range(3):
                from run_enhanced_pipeline import check_dependencies
                result = check_dependencies()
                
            self.log_diagnostic('Pipeline Stress', 'Multiple Calls', 'PASS',
                              "Pipeline birden fazla çağrıya dayanıklı")
                              
        except Exception as e:
            self.log_diagnostic('Pipeline Stress', 'Multiple Calls', 'FAIL',
                              f"Pipeline stres testi hatası: {e}")
        
        # Import stress test
        try:
            modules = ['data_ingestion', 'feature_engineering', 'model_training', 
                      'backtesting', 'advanced_model_training', 'advanced_backtesting']
            
            for _ in range(2):
                for module in modules:
                    __import__(module)
                    
            self.log_diagnostic('Pipeline Stress', 'Import Stress', 'PASS',
                              "Modül import'ları strese dayanıklı")
                              
        except Exception as e:
            self.log_diagnostic('Pipeline Stress', 'Import Stress', 'FAIL',
                              f"Import stres testi hatası: {e}")
    
    def test_configuration_conflicts(self):
        """Konfigürasyon çakışmaları testi"""
        print("⚙️ Konfigürasyon çakışmaları test ediliyor...")
        
        # Feature sayısı tutarlılığı
        selected_features_path = 'models/selected_features.txt'
        model_path = 'models/advanced_xgb_model.joblib'
        
        if os.path.exists(selected_features_path) and os.path.exists(model_path):
            try:
                # Selected features sayısı
                with open(selected_features_path, 'r') as f:
                    selected_features = [line.strip() for line in f.readlines() if line.strip()]
                
                # Model'in beklediği feature sayısı
                import joblib
                model = joblib.load(model_path)
                
                # XGBoost'ta n_features_ attribute'u var mı kontrol et
                if hasattr(model, 'n_features_in_'):
                    model_expected_features = model.n_features_in_
                    
                    if len(selected_features) == model_expected_features:
                        self.log_diagnostic('Configuration', 'Feature Count Consistency', 'PASS',
                                          f"Feature sayısı tutarlı: {len(selected_features)}")
                    else:
                        self.log_diagnostic('Configuration', 'Feature Count Consistency', 'FAIL',
                                          f"Feature sayısı uyumsuz: seçilen={len(selected_features)}, model={model_expected_features}")
                else:
                    self.log_diagnostic('Configuration', 'Feature Count Consistency', 'WARNING',
                                      "Model feature sayısı tespit edilemedi")
                    
            except Exception as e:
                self.log_diagnostic('Configuration', 'Feature Count Consistency', 'FAIL',
                                  f"Feature sayısı kontrolü hatası: {e}")
    
    def generate_diagnostic_report(self):
        """Teşhis raporu oluştur"""
        print("\n" + "="*80)
        print("🔬 DERİNLEMESİNE TESPİT RAPORU")
        print("="*80)
        
        # Kategorilere göre grupla
        categories = {}
        for diag in self.diagnostics:
            cat = diag['category']
            if cat not in categories:
                categories[cat] = {'PASS': [], 'FAIL': [], 'WARNING': []}
            categories[cat][diag['status']].append(diag)
        
        total_pass = sum(len(cat['PASS']) for cat in categories.values())
        total_fail = sum(len(cat['FAIL']) for cat in categories.values())
        total_warning = sum(len(cat['WARNING']) for cat in categories.values())
        
        print(f"\n📊 DERİNLEMESİNE ÖZET:")
        print(f"✅ Başarılı: {total_pass}")
        print(f"⚠️  Uyarı: {total_warning}")
        print(f"❌ Başarısız: {total_fail}")
        
        # Kategori bazında rapor
        for category, tests in categories.items():
            print(f"\n📁 {category.upper()}:")
            
            if tests['FAIL']:
                print(f"  ❌ Başarısız Testler:")
                for test in tests['FAIL']:
                    print(f"    • {test['test_name']}: {test['details']}")
            
            if tests['WARNING']:
                print(f"  ⚠️  Uyarılar:")
                for test in tests['WARNING']:
                    print(f"    • {test['test_name']}: {test['details']}")
            
            if tests['PASS']:
                print(f"  ✅ Başarılı ({len(tests['PASS'])} test)")
        
        # Risk değerlendirmesi
        print(f"\n🎯 RİSK DEĞERLENDİRMESİ:")
        
        critical_risks = []
        if total_fail > 0:
            critical_risks.append(f"{total_fail} kritik başarısızlık")
        
        high_warning_categories = [cat for cat, tests in categories.items() 
                                  if len(tests['WARNING']) > 2]
        if high_warning_categories:
            critical_risks.append(f"Yüksek uyarı kategorileri: {high_warning_categories}")
        
        if critical_risks:
            print(f"  🔴 YÜKSEKRİSK: {', '.join(critical_risks)}")
            risk_level = "HIGH"
        elif total_warning > 5:
            print(f"  🟡 ORTA RİSK: {total_warning} uyarı var")
            risk_level = "MEDIUM"
        else:
            print(f"  🟢 DÜŞÜK RİSK: Sistem stabil görünüyor")
            risk_level = "LOW"
        
        print("="*80)
        
        return {
            'risk_level': risk_level,
            'total_pass': total_pass,
            'total_fail': total_fail,
            'total_warning': total_warning,
            'categories': categories
        }

def main():
    """Ana teşhis fonksiyonu"""
    print("🔬 Derinlemesine Sistem Teşhisi Başlatılıyor...")
    print("="*60)
    
    diagnostics = DeepDiagnostics()
    
    # Tüm testleri çalıştır
    diagnostics.test_data_consistency()
    diagnostics.test_feature_engineering_logic()
    diagnostics.test_model_robustness()
    diagnostics.test_memory_performance()
    diagnostics.test_backtesting_edge_cases()
    diagnostics.test_pipeline_stress()
    diagnostics.test_configuration_conflicts()
    
    # Rapor oluştur
    report = diagnostics.generate_diagnostic_report()
    
    return report

if __name__ == '__main__':
    report = main()
    
    # Exit code'u risk seviyesine göre ayarla
    if report['risk_level'] == 'HIGH':
        sys.exit(2)
    elif report['risk_level'] == 'MEDIUM':
        sys.exit(1)
    else:
        sys.exit(0)
