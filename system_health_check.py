#!/usr/bin/env python3
"""
Sistem Sağlık Kontrolü - Longorshort Trading System
Bu script tüm sistemi test eder ve gizli sorunları ortaya çıkarır.
"""

import os
import sys
import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

# Src klasörünü path'e ekle
sys.path.append('src')

class SystemHealthChecker:
    """
    Sistem sağlığı kontrolü sınıfı
    """
    
    def __init__(self):
        self.issues = []
        self.warnings = []
        self.passed_tests = []
        
    def log_issue(self, severity, component, message):
        """Sorun kaydet"""
        self.issues.append({
            'severity': severity,
            'component': component,
            'message': message
        })
        
    def log_warning(self, component, message):
        """Uyarı kaydet"""
        self.warnings.append({
            'component': component,
            'message': message
        })
        
    def log_pass(self, component, message):
        """Başarılı test kaydet"""
        self.passed_tests.append({
            'component': component,
            'message': message
        })
    
    def check_file_structure(self):
        """Dosya yapısı kontrolü"""
        print("🔍 Dosya yapısı kontrol ediliyor...")
        
        required_files = [
            'src/__init__.py',
            'src/data_ingestion.py',
            'src/feature_engineering.py',
            'src/model_training.py',
            'src/backtesting.py',
            'src/advanced_model_training.py',
            'src/advanced_backtesting.py',
            'src/deep_learning_models.py',
            'run_enhanced_pipeline.py',
            'requirements.txt'
        ]
        
        required_dirs = [
            'data/raw',
            'data/processed',
            'models',
            'src'
        ]
        
        # Dosya kontrolü
        missing_files = []
        for file_path in required_files:
            if not os.path.exists(file_path):
                missing_files.append(file_path)
                
        if missing_files:
            self.log_issue('CRITICAL', 'File Structure', f"Eksik dosyalar: {missing_files}")
        else:
            self.log_pass('File Structure', "Tüm gerekli dosyalar mevcut")
            
        # Dizin kontrolü
        missing_dirs = []
        for dir_path in required_dirs:
            if not os.path.exists(dir_path):
                missing_dirs.append(dir_path)
                
        if missing_dirs:
            self.log_issue('CRITICAL', 'Directory Structure', f"Eksik dizinler: {missing_dirs}")
        else:
            self.log_pass('Directory Structure', "Tüm gerekli dizinler mevcut")
    
    def check_dependencies(self):
        """Bağımlılık kontrolü"""
        print("📦 Bağımlılıklar kontrol ediliyor...")
        
        critical_packages = {
            'pandas': 'pandas',
            'numpy': 'numpy',
            'sklearn': 'scikit-learn',
            'xgboost': 'xgboost',
            'joblib': 'joblib',
            'ccxt': 'ccxt'
        }
        
        optional_packages = {
            'tensorflow': 'tensorflow',
            'optuna': 'optuna',
            'plotly': 'plotly',
            'seaborn': 'seaborn'
        }
        
        missing_critical = []
        missing_optional = []
        
        for package, pip_name in critical_packages.items():
            try:
                __import__(package)
                self.log_pass('Dependencies', f"{package} yüklü")
            except ImportError:
                missing_critical.append(pip_name)
                
        for package, pip_name in optional_packages.items():
            try:
                __import__(package)
                self.log_pass('Dependencies', f"{package} yüklü (opsiyonel)")
            except ImportError:
                missing_optional.append(pip_name)
                
        if missing_critical:
            self.log_issue('CRITICAL', 'Dependencies', f"Eksik kritik paketler: {missing_critical}")
            
        if missing_optional:
            self.log_warning('Dependencies', f"Eksik opsiyonel paketler: {missing_optional}")
    
    def check_data_integrity(self):
        """Veri bütünlüğü kontrolü"""
        print("📊 Veri bütünlüğü kontrol ediliyor...")
        
        # Ham veri kontrolü
        raw_data_path = 'data/raw/BTC_USDT_1h_2023-01-01.csv'
        if os.path.exists(raw_data_path):
            try:
                df_raw = pd.read_csv(raw_data_path)
                
                # Beklenen sütunlar
                expected_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume', 'datetime']
                missing_cols = [col for col in expected_cols if col not in df_raw.columns]
                
                if missing_cols:
                    self.log_issue('HIGH', 'Raw Data', f"Eksik sütunlar: {missing_cols}")
                else:
                    self.log_pass('Raw Data', f"Ham veri tamam ({len(df_raw)} satır)")
                
                # Veri kalitesi kontrolleri
                if df_raw.isnull().sum().sum() > 0:
                    null_counts = df_raw.isnull().sum()
                    self.log_warning('Raw Data', f"NULL değerler: {null_counts[null_counts > 0].to_dict()}")
                    
                # Fiyat anomalileri
                price_cols = ['open', 'high', 'low', 'close']
                for col in price_cols:
                    if col in df_raw.columns:
                        if (df_raw[col] <= 0).any():
                            self.log_issue('HIGH', 'Raw Data', f"{col} sütununda sıfır/negatif değerler")
                        if df_raw[col].std() / df_raw[col].mean() > 2:  # Yüksek volatilite
                            self.log_warning('Raw Data', f"{col} sütununda yüksek volatilite")
                            
            except Exception as e:
                self.log_issue('CRITICAL', 'Raw Data', f"Ham veri okuma hatası: {e}")
        else:
            self.log_issue('CRITICAL', 'Raw Data', "Ham veri dosyası bulunamadı")
            
        # İşlenmiş veri kontrolü
        processed_data_path = 'data/processed/BTC_USDT_1h_2023-01-01_features.csv'
        if os.path.exists(processed_data_path):
            try:
                df_processed = pd.read_csv(processed_data_path)
                
                # Target dağılımı
                if 'target' in df_processed.columns:
                    target_dist = df_processed['target'].value_counts(normalize=True)
                    if target_dist.min() < 0.05:  # %5'ten az
                        self.log_warning('Processed Data', f"Dengesiz target dağılımı: {target_dist.to_dict()}")
                    else:
                        self.log_pass('Processed Data', f"Target dağılımı makul: {target_dist.to_dict()}")
                        
                # Feature sayısı
                feature_count = len([col for col in df_processed.columns if col not in ['timestamp', 'datetime', 'target']])
                if feature_count < 10:
                    self.log_warning('Processed Data', f"Düşük feature sayısı: {feature_count}")
                else:
                    self.log_pass('Processed Data', f"Yeterli feature sayısı: {feature_count}")
                    
            except Exception as e:
                self.log_issue('HIGH', 'Processed Data', f"İşlenmiş veri okuma hatası: {e}")
        else:
            self.log_warning('Processed Data', "İşlenmiş veri dosyası bulunamadı")
    
    def check_model_integrity(self):
        """Model bütünlüğü kontrolü"""
        print("🤖 Model bütünlüğü kontrol ediliyor...")
        
        model_files = {
            'models/advanced_xgb_model.joblib': 'Gelişmiş XGBoost Model',
            'models/advanced_scaler.joblib': 'Gelişmiş Scaler',
            'models/selected_features.txt': 'Seçilen Feature\'lar',
            'models/xgb_model.joblib': 'Temel XGBoost Model',
            'models/scaler.joblib': 'Temel Scaler'
        }
        
        for file_path, description in model_files.items():
            if os.path.exists(file_path):
                try:
                    if file_path.endswith('.joblib'):
                        import joblib
                        model_obj = joblib.load(file_path)
                        
                        # Model tipi kontrolü
                        if 'model' in file_path:
                            if hasattr(model_obj, 'predict'):
                                self.log_pass('Models', f"{description} yüklenebilir")
                            else:
                                self.log_issue('HIGH', 'Models', f"{description} predict metodu yok")
                        elif 'scaler' in file_path:
                            if hasattr(model_obj, 'transform'):
                                self.log_pass('Models', f"{description} yüklenebilir")
                            else:
                                self.log_issue('HIGH', 'Models', f"{description} transform metodu yok")
                                
                    elif file_path.endswith('.txt'):
                        with open(file_path, 'r') as f:
                            features = [line.strip() for line in f.readlines()]
                        if len(features) >= 5:
                            self.log_pass('Models', f"{description} geçerli ({len(features)} feature)")
                        else:
                            self.log_warning('Models', f"{description} az feature ({len(features)})")
                            
                except Exception as e:
                    self.log_issue('HIGH', 'Models', f"{description} yükleme hatası: {e}")
            else:
                self.log_warning('Models', f"{description} bulunamadı")
    
    def check_pipeline_compatibility(self):
        """Pipeline uyumluluğu kontrolü"""
        print("🔄 Pipeline uyumluluğu kontrol ediliyor...")
        
        try:
            # Ana pipeline'ı import et
            from run_enhanced_pipeline import check_dependencies, run_data_pipeline
            
            # Bağımlılık kontrolü
            if check_dependencies():
                self.log_pass('Pipeline', "Bağımlılık kontrolü başarılı")
            else:
                self.log_issue('HIGH', 'Pipeline', "Bağımlılık kontrolü başarısız")
                
        except Exception as e:
            self.log_issue('CRITICAL', 'Pipeline', f"Pipeline import hatası: {e}")
            
        # Module import testleri
        modules_to_test = [
            'data_ingestion',
            'feature_engineering', 
            'model_training',
            'backtesting',
            'advanced_model_training',
            'advanced_backtesting'
        ]
        
        for module_name in modules_to_test:
            try:
                __import__(module_name)
                self.log_pass('Module Import', f"{module_name} import edilebilir")
            except Exception as e:
                self.log_issue('HIGH', 'Module Import', f"{module_name} import hatası: {e}")
    
    def check_feature_compatibility(self):
        """Feature uyumluluğu kontrolü"""
        print("🎯 Feature uyumluluğu kontrol ediliyor...")
        
        # Test setlerini kontrol et
        test_files = [
            'data/processed/BTC_USDT_1h_2023-01-01_test_set.csv',
            'data/processed/BTC_USDT_1h_2023-01-01_advanced_test_set.csv'
        ]
        
        model_files = [
            'models/scaler.joblib',
            'models/advanced_scaler.joblib'
        ]
        
        feature_file = 'models/selected_features.txt'
        
        for test_file in test_files:
            if os.path.exists(test_file):
                try:
                    df_test = pd.read_csv(test_file)
                    test_features = [col for col in df_test.columns if col not in ['timestamp', 'datetime', 'target']]
                    
                    # Selected features ile karşılaştır
                    if os.path.exists(feature_file):
                        with open(feature_file, 'r') as f:
                            selected_features = [line.strip() for line in f.readlines() if line.strip()]
                        
                        missing_in_test = [f for f in selected_features if f not in test_features]
                        extra_in_test = [f for f in test_features if f not in selected_features]
                        
                        if missing_in_test:
                            self.log_warning('Feature Compatibility', 
                                           f"{os.path.basename(test_file)} - Eksik: {missing_in_test}")
                        if extra_in_test:
                            self.log_warning('Feature Compatibility', 
                                           f"{os.path.basename(test_file)} - Fazla: {extra_in_test}")
                        if not missing_in_test and not extra_in_test:
                            self.log_pass('Feature Compatibility', 
                                        f"{os.path.basename(test_file)} feature uyumlu")
                            
                except Exception as e:
                    self.log_issue('HIGH', 'Feature Compatibility', f"Test dosyası okuma hatası: {e}")
    
    def run_integration_tests(self):
        """Entegrasyon testleri"""
        print("🧪 Entegrasyon testleri çalışıyor...")
        
        # Test 1: Model yükleme ve tahmin
        try:
            import joblib
            
            model_path = 'models/advanced_xgb_model.joblib'
            scaler_path = 'models/advanced_scaler.joblib'
            
            if os.path.exists(model_path) and os.path.exists(scaler_path):
                # Sahte veri oluştur
                n_features = 15  # Selected features sayısı
                X_dummy = np.random.randn(10, n_features)
                
                # Model ve scaler yükle
                model = joblib.load(model_path)
                
                # Tahmin testi (scaler bypass)
                from sklearn.preprocessing import StandardScaler
                dummy_scaler = StandardScaler()
                X_scaled = dummy_scaler.fit_transform(X_dummy)
                
                predictions = model.predict(X_scaled)
                probabilities = model.predict_proba(X_scaled)
                
                if len(predictions) == 10 and len(probabilities) == 10:
                    self.log_pass('Integration', "Model tahmin testi başarılı")
                else:
                    self.log_issue('HIGH', 'Integration', "Model tahmin boyutu hatası")
                    
            else:
                self.log_warning('Integration', "Model dosyaları bulunamadı")
                
        except Exception as e:
            self.log_issue('HIGH', 'Integration', f"Model test hatası: {e}")
            
        # Test 2: Backtesting fonksiyonu
        try:
            from advanced_backtesting import AdvancedBacktester
            
            backtester = AdvancedBacktester(initial_capital=1000.0)
            self.log_pass('Integration', "AdvancedBacktester oluşturulabilir")
            
        except Exception as e:
            self.log_issue('HIGH', 'Integration', f"Backtester test hatası: {e}")
    
    def generate_report(self):
        """Detaylı rapor oluştur"""
        print("\n" + "="*80)
        print("📋 SİSTEM SAĞLIK RAPORU")
        print("="*80)
        
        # Özet istatistikler
        total_issues = len(self.issues)
        critical_issues = len([i for i in self.issues if i['severity'] == 'CRITICAL'])
        high_issues = len([i for i in self.issues if i['severity'] == 'HIGH'])
        total_warnings = len(self.warnings)
        total_passed = len(self.passed_tests)
        
        print(f"\n📊 ÖZET:")
        print(f"✅ Başarılı Testler: {total_passed}")
        print(f"⚠️  Uyarılar: {total_warnings}")
        print(f"❌ Toplam Sorun: {total_issues}")
        print(f"🔴 Kritik Sorunlar: {critical_issues}")
        print(f"🟡 Yüksek Öncelik: {high_issues}")
        
        # Kritik sorunlar
        if critical_issues > 0:
            print(f"\n🔴 KRİTİK SORUNLAR:")
            for issue in self.issues:
                if issue['severity'] == 'CRITICAL':
                    print(f"  ❌ {issue['component']}: {issue['message']}")
        
        # Yüksek öncelik sorunlar
        if high_issues > 0:
            print(f"\n🟡 YÜKSEK ÖNCELİK SORUNLAR:")
            for issue in self.issues:
                if issue['severity'] == 'HIGH':
                    print(f"  ⚠️  {issue['component']}: {issue['message']}")
        
        # Uyarılar
        if total_warnings > 0:
            print(f"\n⚠️  UYARILAR:")
            for warning in self.warnings:
                print(f"  ⚠️  {warning['component']}: {warning['message']}")
        
        # Başarılı testler
        if total_passed > 0:
            print(f"\n✅ BAŞARILI TESTLER:")
            component_groups = {}
            for test in self.passed_tests:
                component = test['component']
                if component not in component_groups:
                    component_groups[component] = []
                component_groups[component].append(test['message'])
            
            for component, messages in component_groups.items():
                print(f"  📁 {component}: {len(messages)} test başarılı")
        
        # Genel durum
        print(f"\n🎯 GENEL DURUM:")
        if critical_issues == 0 and high_issues == 0:
            if total_warnings == 0:
                print("  🟢 SİSTEM TAMAMEN SAĞLIKLI")
                health_score = 100
            else:
                print("  🟡 SİSTEM BÜYÜK ÖLÇÜDE SAĞLIKLI (Küçük uyarılar var)")
                health_score = 85
        elif critical_issues == 0:
            print("  🟠 SİSTEM KULLANILABILIR (Bazı sorunlar var)")
            health_score = 70
        else:
            print("  🔴 SİSTEM KRİTİK SORUNLAR İÇERİYOR")
            health_score = 40
            
        print(f"  📊 Sağlık Skoru: {health_score}/100")
        
        print("="*80)
        
        return {
            'health_score': health_score,
            'critical_issues': critical_issues,
            'high_issues': high_issues,
            'warnings': total_warnings,
            'passed_tests': total_passed,
            'is_healthy': critical_issues == 0 and high_issues == 0
        }

def main():
    """Ana kontrol fonksiyonu"""
    print("🏥 Sistem Sağlık Kontrolü Başlatılıyor...")
    print("="*60)
    
    checker = SystemHealthChecker()
    
    # Tüm kontrolleri çalıştır
    checker.check_file_structure()
    checker.check_dependencies()
    checker.check_data_integrity()
    checker.check_model_integrity()
    checker.check_pipeline_compatibility()
    checker.check_feature_compatibility()
    checker.run_integration_tests()
    
    # Rapor oluştur
    report = checker.generate_report()
    
    return report

if __name__ == '__main__':
    report = main()
    
    # Exit code'u sağlık durumuna göre ayarla
    if report['critical_issues'] > 0:
        sys.exit(2)  # Kritik hata
    elif report['high_issues'] > 0:
        sys.exit(1)  # Yüksek öncelik hata
    else:
        sys.exit(0)  # Başarılı
