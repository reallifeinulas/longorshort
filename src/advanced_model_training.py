import os
import pandas as pd
import numpy as np
import xgboost as xgb
from sklearn.model_selection import RandomizedSearchCV, TimeSeriesSplit
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, classification_report
from sklearn.feature_selection import SelectKBest, f_classif, RFE
import joblib
import warnings
warnings.filterwarnings('ignore')

class AdvancedModelTrainer:
    """
    Gelişmiş model eğitimi sınıfı - hyperparameter tuning ve feature selection içerir
    """
    
    def __init__(self, random_state=42):
        self.random_state = random_state
        self.best_model = None
        self.scaler = None
        self.feature_selector = None
        self.selected_features = None
        
    def hyperparameter_tuning(self, X_train, y_train, cv_folds=3):
        """
        XGBoost için hyperparameter tuning yapar
        """
        print("🔧 Hyperparameter tuning başlatılıyor...")
        
        # Parametre aralıkları
        param_distributions = {
            'n_estimators': [100, 200, 300, 500],
            'max_depth': [3, 4, 5, 6, 7],
            'learning_rate': [0.01, 0.05, 0.1, 0.15, 0.2],
            'subsample': [0.8, 0.9, 1.0],
            'colsample_bytree': [0.8, 0.9, 1.0],
            'reg_alpha': [0, 0.1, 0.5, 1.0],
            'reg_lambda': [0, 0.1, 0.5, 1.0]
        }
        
        # Class imbalance için weight hesaplama
        scale_pos_weight = y_train.value_counts()[0] / y_train.value_counts()[1]
        
        # Base model
        base_model = xgb.XGBClassifier(
            objective='binary:logistic',
            eval_metric='logloss',
            use_label_encoder=False,
            scale_pos_weight=scale_pos_weight,
            random_state=self.random_state
        )
        
        # Time series cross validation
        tscv = TimeSeriesSplit(n_splits=cv_folds)
        
        # Randomized search
        random_search = RandomizedSearchCV(
            estimator=base_model,
            param_distributions=param_distributions,
            n_iter=50,  # 50 farklı kombinasyon dene
            cv=tscv,
            scoring='f1',
            n_jobs=-1,
            random_state=self.random_state,
            verbose=1
        )
        
        random_search.fit(X_train, y_train)
        
        print(f"✅ En iyi parametreler: {random_search.best_params_}")
        print(f"✅ En iyi CV F1 score: {random_search.best_score_:.4f}")
        
        return random_search.best_estimator_
    
    def feature_selection(self, X_train, y_train, X_val, y_val, method='rfe', k=15):
        """
        Feature selection yapar
        """
        print(f"🎯 Feature selection başlatılıyor ({method} metodu)...")
        
        if method == 'univariate':
            # Univariate feature selection
            selector = SelectKBest(score_func=f_classif, k=k)
            X_train_selected = selector.fit_transform(X_train, y_train)
            X_val_selected = selector.transform(X_val)
            selected_features = X_train.columns[selector.get_support()].tolist()
            
        elif method == 'rfe':
            # Recursive Feature Elimination
            base_model = xgb.XGBClassifier(random_state=self.random_state)
            selector = RFE(estimator=base_model, n_features_to_select=k, step=1)
            X_train_selected = selector.fit_transform(X_train, y_train)
            X_val_selected = selector.transform(X_val)
            selected_features = X_train.columns[selector.support_].tolist()
            
        else:
            # Feature importance based selection
            temp_model = xgb.XGBClassifier(random_state=self.random_state)
            temp_model.fit(X_train, y_train)
            
            # En önemli k feature'ı seç
            feature_importance = pd.DataFrame({
                'feature': X_train.columns,
                'importance': temp_model.feature_importances_
            }).sort_values('importance', ascending=False)
            
            selected_features = feature_importance.head(k)['feature'].tolist()
            X_train_selected = X_train[selected_features]
            X_val_selected = X_val[selected_features]
            selector = None
        
        print(f"✅ Seçilen {len(selected_features)} feature:")
        for i, feature in enumerate(selected_features, 1):
            print(f"  {i:2d}. {feature}")
        
        self.feature_selector = selector
        self.selected_features = selected_features
        
        return X_train_selected, X_val_selected, selected_features
    
    def train_advanced_model(self, processed_data_path, models_dir, 
                           feature_selection_method='rfe', k_features=15):
        """
        Gelişmiş model eğitimi pipeline'ı
        """
        print("🚀 Gelişmiş model eğitimi başlatılıyor...")
        
        # Veri yükleme
        print(f"📊 Veri yükleniyor: {processed_data_path}")
        df = pd.read_csv(processed_data_path)
        
        # Veri hazırlığı
        features_to_exclude = ['timestamp', 'datetime', 'target']
        X = df.drop(columns=features_to_exclude)
        y = df['target']
        
        print(f"📈 Veri boyutu: {X.shape}")
        print(f"📊 Target dağılımı:")
        print(y.value_counts(normalize=True))
        
        # Kronolojik bölünme
        train_size = int(0.7 * len(df))
        val_size = int(0.15 * len(df))
        
        X_train, y_train = X[:train_size], y[:train_size]
        X_val, y_val = X[train_size:train_size + val_size], y[train_size:train_size + val_size]
        X_test, y_test = X[train_size + val_size:], y[train_size + val_size:]
        
        print(f"✂️  Train: {len(X_train)}, Validation: {len(X_val)}, Test: {len(X_test)}")
        
        # Feature scaling
        print("⚖️  Feature scaling...")
        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_val_scaled = self.scaler.transform(X_val)
        X_test_scaled = self.scaler.transform(X_test)
        
        # DataFrame'e geri çevir
        X_train_scaled = pd.DataFrame(X_train_scaled, columns=X_train.columns)
        X_val_scaled = pd.DataFrame(X_val_scaled, columns=X_val.columns)
        X_test_scaled = pd.DataFrame(X_test_scaled, columns=X_test.columns)
        
        # Feature selection
        X_train_selected, X_val_selected, selected_features = self.feature_selection(
            X_train_scaled, y_train, X_val_scaled, y_val, 
            method=feature_selection_method, k=k_features
        )
        
        # Hyperparameter tuning
        self.best_model = self.hyperparameter_tuning(X_train_selected, y_train)
        
        # Model evaluation
        print("📊 Model değerlendiriliyor...")
        y_pred_val = self.best_model.predict(X_val_selected)
        y_pred_proba_val = self.best_model.predict_proba(X_val_selected)[:, 1]
        
        # Metrikler
        accuracy = accuracy_score(y_val, y_pred_val)
        precision = precision_score(y_val, y_pred_val)
        recall = recall_score(y_val, y_pred_val)
        f1 = f1_score(y_val, y_pred_val)
        
        print("\n🎯 Validation Sonuçları:")
        print(f"  Accuracy:  {accuracy:.4f}")
        print(f"  Precision: {precision:.4f}")
        print(f"  Recall:    {recall:.4f}")
        print(f"  F1-Score:  {f1:.4f}")
        
        print(f"\n📋 Detaylı Classification Report:")
        print(classification_report(y_val, y_pred_val))
        
        # Feature importance
        if hasattr(self.best_model, 'feature_importances_'):
            feature_importance = pd.DataFrame({
                'feature': selected_features,
                'importance': self.best_model.feature_importances_
            }).sort_values('importance', ascending=False)
            
            print(f"\n🏆 Top 10 En Önemli Feature:")
            for i, (_, row) in enumerate(feature_importance.head(10).iterrows(), 1):
                print(f"  {i:2d}. {row['feature']}: {row['importance']:.4f}")
        
        # Model kaydetme
        print("\n💾 Model ve componentler kaydediliyor...")
        os.makedirs(models_dir, exist_ok=True)
        
        # Ana model ve scaler
        joblib.dump(self.best_model, os.path.join(models_dir, 'advanced_xgb_model.joblib'))
        joblib.dump(self.scaler, os.path.join(models_dir, 'advanced_scaler.joblib'))
        
        # Feature selector ve feature listesi
        if self.feature_selector:
            joblib.dump(self.feature_selector, os.path.join(models_dir, 'feature_selector.joblib'))
        
        # Seçilen feature'ları kaydet
        with open(os.path.join(models_dir, 'selected_features.txt'), 'w') as f:
            for feature in selected_features:
                f.write(f"{feature}\n")
        
        # Test seti kaydetme (advanced backtesting için)
        X_test_selected = pd.DataFrame(X_test_scaled)[selected_features]
        test_df = pd.concat([X_test_selected, y_test.reset_index(drop=True)], axis=1)
        test_df.to_csv(processed_data_path.replace('_features.csv', '_advanced_test_set.csv'), index=False)
        
        print("✅ Gelişmiş model eğitimi tamamlandı!")
        
        return {
            'model': self.best_model,
            'scaler': self.scaler,
            'selected_features': selected_features,
            'validation_metrics': {
                'accuracy': accuracy,
                'precision': precision,
                'recall': recall,
                'f1': f1
            }
        }

def main():
    """
    Ana fonksiyon
    """
    trainer = AdvancedModelTrainer()
    
    processed_dir = 'data/processed'
    models_directory = 'models'
    
    try:
        # Feature dosyasını bul
        processed_filename = [f for f in os.listdir(processed_dir) if f.endswith('_features.csv')][0]
        processed_filepath = os.path.join(processed_dir, processed_filename)
        
        # Gelişmiş model eğitimi
        results = trainer.train_advanced_model(
            processed_filepath, 
            models_directory,
            feature_selection_method='rfe',  # 'rfe', 'univariate', 'importance'
            k_features=15
        )
        
        print(f"\n🎉 Eğitim tamamlandı! F1-Score: {results['validation_metrics']['f1']:.4f}")
        
    except IndexError:
        print(f"❌ Hata: '{processed_dir}' dizininde feature dosyası bulunamadı.")
        print("Lütfen önce feature engineering scriptini çalıştırın.")
    except Exception as e:
        print(f"❌ Beklenmeyen hata: {e}")

if __name__ == '__main__':
    main()
