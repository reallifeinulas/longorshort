import os
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, classification_report
import joblib
import warnings
warnings.filterwarnings('ignore')

# TensorFlow/Keras import'ları - opsiyonel
try:
    import tensorflow as tf
    from tensorflow.keras.models import Sequential, Model
    from tensorflow.keras.layers import LSTM, Dense, Dropout, Input, Conv1D, MaxPooling1D, Flatten
    from tensorflow.keras.optimizers import Adam
    from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau
    TENSORFLOW_AVAILABLE = True
    print("✅ TensorFlow kullanılabilir")
except ImportError:
    TENSORFLOW_AVAILABLE = False
    print("⚠️  TensorFlow bulunamadı. pip install tensorflow ile yükleyebilirsiniz.")

class TimeSeriesPreprocessor:
    """
    Zaman serisi verilerini deep learning modelleri için hazırlar
    """
    
    def __init__(self, sequence_length=24, target_col='target'):
        self.sequence_length = sequence_length
        self.target_col = target_col
        self.scaler = None
        self.feature_columns = None
        
    def create_sequences(self, data, features):
        """
        Zaman serisi sekansları oluşturur
        
        :param data: DataFrame
        :param features: Feature sütun listesi
        :return: X (sequences), y (targets)
        """
        X, y = [], []
        
        for i in range(self.sequence_length, len(data)):
            # Son sequence_length kadar feature'ı al
            sequence = data[features].iloc[i-self.sequence_length:i].values
            target = data[self.target_col].iloc[i]
            
            X.append(sequence)
            y.append(target)
            
        return np.array(X), np.array(y)
    
    def prepare_data(self, df, test_split=0.15, val_split=0.15):
        """
        Veriyi deep learning için hazırlar
        """
        # Feature'ları belirti
        features_to_exclude = ['timestamp', 'datetime', 'target']
        features = [col for col in df.columns if col not in features_to_exclude]
        self.feature_columns = features
        
        print(f"📊 Toplam feature sayısı: {len(features)}")
        print(f"🔢 Sequence length: {self.sequence_length}")
        
        # Scaling
        self.scaler = StandardScaler()
        df_scaled = df.copy()
        df_scaled[features] = self.scaler.fit_transform(df[features])
        
        # Sequence'lar oluştur
        X, y = self.create_sequences(df_scaled, features)
        
        print(f"📈 Sequence shape: {X.shape}")
        print(f"🎯 Target shape: {y.shape}")
        
        # Kronolojik split
        n_samples = len(X)
        train_size = int((1 - test_split - val_split) * n_samples)
        val_size = int(val_split * n_samples)
        
        X_train = X[:train_size]
        y_train = y[:train_size]
        X_val = X[train_size:train_size + val_size]
        y_val = y[train_size:train_size + val_size]
        X_test = X[train_size + val_size:]
        y_test = y[train_size + val_size:]
        
        print(f"✂️  Train: {len(X_train)}, Val: {len(X_val)}, Test: {len(X_test)}")
        print(f"📊 Target distribution (train): {np.bincount(y_train.astype(int))}")
        
        return (X_train, y_train), (X_val, y_val), (X_test, y_test)

class LSTMModel:
    """
    LSTM tabanlı tahmin modeli
    """
    
    def __init__(self, sequence_length=24, n_features=10):
        self.sequence_length = sequence_length
        self.n_features = n_features
        self.model = None
        self.history = None
        
    def build_model(self, lstm_units=[50, 30], dropout_rate=0.2, learning_rate=0.001):
        """
        LSTM modeli oluşturur
        """
        if not TENSORFLOW_AVAILABLE:
            raise ImportError("TensorFlow gerekli! pip install tensorflow")
            
        model = Sequential()
        
        # İlk LSTM katmanı
        model.add(LSTM(
            units=lstm_units[0],
            return_sequences=True if len(lstm_units) > 1 else False,
            input_shape=(self.sequence_length, self.n_features)
        ))
        model.add(Dropout(dropout_rate))
        
        # Ek LSTM katmanları
        for i, units in enumerate(lstm_units[1:]):
            return_seq = i < len(lstm_units) - 2
            model.add(LSTM(units=units, return_sequences=return_seq))
            model.add(Dropout(dropout_rate))
        
        # Çıkış katmanı
        model.add(Dense(1, activation='sigmoid'))
        
        # Compile
        model.compile(
            optimizer=Adam(learning_rate=learning_rate),
            loss='binary_crossentropy',
            metrics=['accuracy', 'precision', 'recall']
        )
        
        self.model = model
        return model
    
    def train(self, X_train, y_train, X_val, y_val, epochs=100, batch_size=32, patience=15):
        """
        Modeli eğitir
        """
        if self.model is None:
            raise ValueError("Model henüz oluşturulmamış! build_model() çağırın.")
        
        # Callbacks
        early_stopping = EarlyStopping(
            monitor='val_loss',
            patience=patience,
            restore_best_weights=True
        )
        
        reduce_lr = ReduceLROnPlateau(
            monitor='val_loss',
            factor=0.5,
            patience=10,
            min_lr=1e-6
        )
        
        # Class weight hesaplama
        class_counts = np.bincount(y_train.astype(int))
        total_samples = len(y_train)
        class_weight = {
            0: total_samples / (2 * class_counts[0]),
            1: total_samples / (2 * class_counts[1])
        }
        
        print(f"⚖️  Class weights: {class_weight}")
        
        # Eğitim
        self.history = self.model.fit(
            X_train, y_train,
            validation_data=(X_val, y_val),
            epochs=epochs,
            batch_size=batch_size,
            callbacks=[early_stopping, reduce_lr],
            class_weight=class_weight,
            verbose=1
        )
        
        return self.history
    
    def evaluate(self, X_test, y_test):
        """
        Model performansını değerlendirir
        """
        # Tahminler
        y_pred_proba = self.model.predict(X_test)
        y_pred = (y_pred_proba > 0.5).astype(int).flatten()
        
        # Metrikler
        accuracy = accuracy_score(y_test, y_pred)
        precision = precision_score(y_test, y_pred)
        recall = recall_score(y_test, y_pred)
        f1 = f1_score(y_test, y_pred)
        
        print(f"\n🎯 LSTM Model Performansı:")
        print(f"  Accuracy:  {accuracy:.4f}")
        print(f"  Precision: {precision:.4f}")
        print(f"  Recall:    {recall:.4f}")
        print(f"  F1-Score:  {f1:.4f}")
        
        print(f"\n📋 Detaylı Rapor:")
        print(classification_report(y_test, y_pred))
        
        return {
            'accuracy': accuracy,
            'precision': precision,
            'recall': recall,
            'f1': f1,
            'predictions': y_pred,
            'probabilities': y_pred_proba.flatten()
        }

class CNNModel:
    """
    1D CNN tabanlı tahmin modeli (alternatif)
    """
    
    def __init__(self, sequence_length=24, n_features=10):
        self.sequence_length = sequence_length
        self.n_features = n_features
        self.model = None
        
    def build_model(self, filters=[32, 64], kernel_size=3, dropout_rate=0.2, learning_rate=0.001):
        """
        1D CNN modeli oluşturur
        """
        if not TENSORFLOW_AVAILABLE:
            raise ImportError("TensorFlow gerekli!")
            
        model = Sequential()
        
        # İlk Conv1D katmanı
        model.add(Conv1D(
            filters=filters[0],
            kernel_size=kernel_size,
            activation='relu',
            input_shape=(self.sequence_length, self.n_features)
        ))
        model.add(MaxPooling1D(pool_size=2))
        model.add(Dropout(dropout_rate))
        
        # Ek Conv1D katmanları
        for filter_size in filters[1:]:
            model.add(Conv1D(filters=filter_size, kernel_size=kernel_size, activation='relu'))
            model.add(MaxPooling1D(pool_size=2))
            model.add(Dropout(dropout_rate))
        
        # Flatten ve Dense katmanları
        model.add(Flatten())
        model.add(Dense(50, activation='relu'))
        model.add(Dropout(dropout_rate))
        model.add(Dense(1, activation='sigmoid'))
        
        # Compile
        model.compile(
            optimizer=Adam(learning_rate=learning_rate),
            loss='binary_crossentropy',
            metrics=['accuracy']
        )
        
        self.model = model
        return model

def train_deep_learning_models(processed_data_path, models_dir, sequence_length=24):
    """
    Deep learning modellerini eğitir
    """
    if not TENSORFLOW_AVAILABLE:
        print("❌ TensorFlow bulunamadı. Klasik ML modellerini kullanın.")
        return None
    
    print("🧠 Deep Learning modelleri eğitiliyor...")
    
    # Veri yükleme
    df = pd.read_csv(processed_data_path)
    print(f"📊 Veri boyutu: {df.shape}")
    
    # Veri hazırlama
    preprocessor = TimeSeriesPreprocessor(sequence_length=sequence_length)
    (X_train, y_train), (X_val, y_val), (X_test, y_test) = preprocessor.prepare_data(df)
    
    n_features = X_train.shape[2]
    
    # LSTM modeli
    print("\n🔄 LSTM modeli eğitiliyor...")
    lstm_model = LSTMModel(sequence_length=sequence_length, n_features=n_features)
    lstm_model.build_model(lstm_units=[64, 32], dropout_rate=0.3)
    
    print(f"🏗️  LSTM Model Yapısı:")
    lstm_model.model.summary()
    
    # LSTM eğitimi
    lstm_history = lstm_model.train(
        X_train, y_train, X_val, y_val,
        epochs=50, batch_size=32, patience=10
    )
    
    # LSTM değerlendirme
    lstm_results = lstm_model.evaluate(X_test, y_test)
    
    # CNN modeli (opsiyonel)
    print("\n🔄 CNN modeli eğitiliyor...")
    cnn_model = CNNModel(sequence_length=sequence_length, n_features=n_features)
    cnn_model.build_model(filters=[32, 64, 32], kernel_size=3)
    
    # Kısa CNN eğitimi
    cnn_model.model.fit(
        X_train, y_train,
        validation_data=(X_val, y_val),
        epochs=30,
        batch_size=32,
        verbose=0
    )
    
    # CNN değerlendirme
    cnn_pred_proba = cnn_model.model.predict(X_test)
    cnn_pred = (cnn_pred_proba > 0.5).astype(int).flatten()
    cnn_f1 = f1_score(y_test, cnn_pred)
    
    print(f"\n📊 CNN F1-Score: {cnn_f1:.4f}")
    
    # Model kaydetme
    print(f"\n💾 Modeller kaydediliyor...")
    os.makedirs(models_dir, exist_ok=True)
    
    # LSTM kaydet
    lstm_model.model.save(os.path.join(models_dir, 'lstm_model.h5'))
    joblib.dump(preprocessor.scaler, os.path.join(models_dir, 'lstm_scaler.joblib'))
    
    # CNN kaydet
    cnn_model.model.save(os.path.join(models_dir, 'cnn_model.h5'))
    
    # Test veri kaydet (deep learning backtesting için)
    test_df = pd.DataFrame(X_test.reshape(X_test.shape[0], -1))
    test_df['target'] = y_test
    test_df.to_csv(processed_data_path.replace('_features.csv', '_dl_test_set.csv'), index=False)
    
    print(f"✅ Deep learning modelleri kaydedildi!")
    print(f"🎯 LSTM F1-Score: {lstm_results['f1']:.4f}")
    print(f"🎯 CNN F1-Score: {cnn_f1:.4f}")
    
    return {
        'lstm': lstm_model,
        'cnn': cnn_model,
        'preprocessor': preprocessor,
        'lstm_results': lstm_results,
        'test_data': (X_test, y_test)
    }

def compare_models(processed_data_path, models_dir):
    """
    Farklı model türlerini karşılaştırır
    """
    print("🏆 Model karşılaştırması yapılıyor...")
    
    results = {}
    
    # XGBoost sonuçları (eğer mevcut ise)
    try:
        # Advanced XGBoost
        advanced_model_path = os.path.join(models_dir, 'advanced_xgb_model.joblib')
        if os.path.exists(advanced_model_path):
            model = joblib.load(advanced_model_path)
            # Basit değerlendirme yapılabilir
            results['Advanced XGBoost'] = "Mevcut"
        
        # Normal XGBoost
        normal_model_path = os.path.join(models_dir, 'xgb_model.joblib')
        if os.path.exists(normal_model_path):
            results['XGBoost'] = "Mevcut"
            
    except Exception as e:
        print(f"⚠️  XGBoost modelleri yüklenemedi: {e}")
    
    # Deep Learning sonuçları
    if TENSORFLOW_AVAILABLE:
        try:
            dl_results = train_deep_learning_models(processed_data_path, models_dir)
            if dl_results:
                results['LSTM'] = f"F1: {dl_results['lstm_results']['f1']:.4f}"
                results['CNN'] = "Eğitildi"
        except Exception as e:
            print(f"⚠️  Deep Learning modelleri eğitilemedi: {e}")
    
    print(f"\n🏆 MODEL KARŞILAŞTIRMASI:")
    print("="*40)
    for model_name, result in results.items():
        print(f"  {model_name:15s}: {result}")
    print("="*40)
    
    return results

def main():
    """
    Ana fonksiyon
    """
    processed_dir = 'data/processed'
    models_directory = 'models'
    
    try:
        # Feature dosyasını bul
        processed_files = [f for f in os.listdir(processed_dir) if f.endswith('_features.csv')]
        if not processed_files:
            print("❌ Feature dosyası bulunamadı!")
            return
            
        processed_filepath = os.path.join(processed_dir, processed_files[0])
        print(f"📂 Veri dosyası: {processed_filepath}")
        
        # Model karşılaştırması yap
        results = compare_models(processed_filepath, models_directory)
        
    except Exception as e:
        print(f"❌ Hata: {e}")

if __name__ == '__main__':
    main()
