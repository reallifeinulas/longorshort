import os
import pandas as pd
import numpy as np
import joblib
from typing import Dict, List, Tuple, Optional
import warnings
warnings.filterwarnings('ignore')

class AdvancedBacktester:
    """
    Gelişmiş backtesting sistemi - dinamik stop-loss, take-profit, 
    akıllı pozisyon boyutlandırma ve walk-forward analizi
    """
    
    def __init__(self, initial_capital: float = 10000.0, transaction_cost: float = 0.001):
        self.initial_capital = initial_capital
        self.transaction_cost = transaction_cost
        self.reset_portfolio()
        
    def reset_portfolio(self):
        """Portfolio durumunu sıfırla"""
        self.capital = self.initial_capital
        self.position_size = 0.0
        self.portfolio_history = []
        self.trades = []
        self.in_position = False
        self.entry_price = 0.0
        self.entry_index = 0
        
    def calculate_position_size(self, signal_confidence: float, risk_per_trade: float = 0.02,
                              confidence_scaling: bool = True) -> float:
        """
        Akıllı pozisyon boyutlandırma
        
        :param signal_confidence: Model confidence (0-1)
        :param risk_per_trade: Toplam portföyün yüzde kaçı risk edilecek
        :param confidence_scaling: Confidence'a göre pozisyon büyüklüğü ayarla
        """
        if confidence_scaling:
            # Confidence'a göre pozisyon boyutunu ayarla
            # Düşük confidence -> küçük pozisyon, yüksek confidence -> büyük pozisyon
            confidence_multiplier = max(0.1, min(2.0, signal_confidence * 2))
            effective_risk = risk_per_trade * confidence_multiplier
        else:
            effective_risk = risk_per_trade
            
        # Kullanılabilir sermayenin belirli bir yüzdesini kullan
        position_value = self.capital * effective_risk
        return position_value
    
    def check_stop_loss_take_profit(self, current_price: float, 
                                   stop_loss_pct: float = 0.02, 
                                   take_profit_pct: float = 0.05) -> bool:
        """
        Stop-loss ve take-profit kontrolü
        
        :param current_price: Mevcut fiyat
        :param stop_loss_pct: Stop-loss yüzdesi (2% = 0.02)
        :param take_profit_pct: Take-profit yüzdesi (5% = 0.05)
        :return: Pozisyon kapatılmalı mı?
        """
        if not self.in_position:
            return False
            
        price_change = (current_price - self.entry_price) / self.entry_price
        
        # Stop-loss kontrolü
        if price_change <= -stop_loss_pct:
            return True
            
        # Take-profit kontrolü  
        if price_change >= take_profit_pct:
            return True
            
        return False
    
    def execute_trade(self, trade_type: str, price: float, confidence: float = 0.5):
        """
        İşlem gerçekleştir
        """
        if trade_type == 'buy' and not self.in_position:
            # Pozisyon boyutunu hesapla
            position_value = self.calculate_position_size(confidence)
            position_value = min(position_value, self.capital)  # Mevcut sermayeyi aşmasın
            
            if position_value > 0:
                # İşlem maliyeti
                net_position_value = position_value * (1 - self.transaction_cost)
                self.position_size = net_position_value / price
                self.capital -= position_value
                self.in_position = True
                self.entry_price = price
                self.entry_index = len(self.portfolio_history)
                
                self.trades.append({
                    'type': 'buy',
                    'price': price,
                    'position_size': self.position_size,
                    'capital_used': position_value,
                    'confidence': confidence,
                    'index': len(self.portfolio_history)
                })
                
        elif trade_type == 'sell' and self.in_position:
            # Pozisyonu kapat
            sell_value = self.position_size * price * (1 - self.transaction_cost)
            self.capital += sell_value
            
            self.trades.append({
                'type': 'sell',
                'price': price,
                'position_size': self.position_size,
                'capital_gained': sell_value,
                'profit_loss': sell_value - (self.entry_price * self.position_size),
                'hold_period': len(self.portfolio_history) - self.entry_index,
                'index': len(self.portfolio_history)
            })
            
            self.position_size = 0.0
            self.in_position = False
            self.entry_price = 0.0
    
    def run_advanced_backtest(self, model_path: str, scaler_path: str, test_data_path: str,
                            stop_loss_pct: float = 0.02, take_profit_pct: float = 0.05,
                            max_hold_period: int = 24, confidence_threshold: float = 0.6,
                            risk_per_trade: float = 0.02) -> Dict:
        """
        Gelişmiş backtesting simülasyonu
        """
        print("🚀 Gelişmiş backtesting başlatılıyor...")
        
        # Model ve veri yükleme
        try:
            model = joblib.load(model_path)
            scaler = joblib.load(scaler_path)
            test_df = pd.read_csv(test_data_path)
            
            # Selected features yükle
            selected_features_path = os.path.join(os.path.dirname(model_path), 'selected_features.txt')
            if os.path.exists(selected_features_path):
                with open(selected_features_path, 'r') as f:
                    selected_features = [line.strip() for line in f.readlines()]
                print(f"📋 {len(selected_features)} seçili feature kullanılıyor")
            else:
                # Fallback: target hariç tüm feature'lar
                features_to_exclude = ['timestamp', 'datetime', 'target']
                selected_features = [col for col in test_df.columns if col not in features_to_exclude]
                print(f"⚠️  Tüm feature'lar kullanılıyor: {len(selected_features)}")
                
        except Exception as e:
            print(f"❌ Dosya yükleme hatası: {e}")
            return {}
        
        # Feature'ları hazırla
        X_test = test_df[selected_features]
        
        # Scaler'in beklediği feature'ları kontrol et
        try:
            X_test_scaled = scaler.transform(X_test)
        except ValueError as e:
            print(f"⚠️  Feature uyumsuzluğu detected: {e}")
            print("🔄 Feature matching bypass'ı uyguluyoruz...")
            
            # Scaler'in fit edildiği feature isimlerini al
            scaler_features = scaler.feature_names_in_
            print(f"📊 Scaler bekliyor: {len(scaler_features)} feature")
            print(f"📊 Mevcut: {len(selected_features)} feature")
            
            # Mevcut olan feature'ları scaler feature'ları ile eşleştir
            common_features = [f for f in scaler_features if f in test_df.columns]
            missing_features = [f for f in scaler_features if f not in test_df.columns]
            
            print(f"✅ Ortak feature'lar: {len(common_features)}")
            print(f"❌ Eksik feature'lar: {missing_features}")
            
            if len(common_features) >= 10:  # En az 10 feature varsa devam et
                # Scaler bypass - sadece seçilen feature'ları kullan
                print("🔄 Scaler bypass - sadece seçilen feature'ları kullanıyoruz...")
                from sklearn.preprocessing import StandardScaler
                
                # Sadece common feature'lar için yeni scaler oluştur
                X_test_common = test_df[common_features]
                bypass_scaler = StandardScaler()
                X_test_scaled = bypass_scaler.fit_transform(X_test_common)
                print(f"✅ Bypass scaler uygulandı - {len(common_features)} feature kullanılıyor")
            else:
                print(f"❌ Yeterli ortak feature yok! Basic backtesting'i kullanın.")
                return {}
        
        # Tahminler ve confidence'ları al
        predictions = model.predict(X_test_scaled)
        prediction_probabilities = model.predict_proba(X_test_scaled)[:, 1]
        
        print(f"📊 Test veri boyutu: {len(test_df)}")
        print(f"🎯 Toplam alım sinyali: {sum(predictions)}")
        print(f"🎯 Confidence threshold: {confidence_threshold}")
        
        # Portfolio sıfırlama
        self.reset_portfolio()
        forced_sell_counter = 0
        
        # Simülasyon döngüsü
        for i in range(len(test_df)):
            current_price = test_df['close'].iloc[i]
            signal = predictions[i]
            confidence = prediction_probabilities[i]
            
            # Portfolio değerini güncelle
            current_portfolio_value = self.capital + (self.position_size * current_price)
            self.portfolio_history.append(current_portfolio_value)
            
            # Stop-loss / Take-profit kontrolü
            if self.check_stop_loss_take_profit(current_price, stop_loss_pct, take_profit_pct):
                self.execute_trade('sell', current_price, confidence)
                continue
            
            # Maksimum tutma süresi kontrolü
            if self.in_position and (len(self.portfolio_history) - self.entry_index) >= max_hold_period:
                self.execute_trade('sell', current_price, confidence)
                forced_sell_counter += 1
                continue
            
            # Yeni alım sinyali kontrolü
            if signal == 1 and confidence >= confidence_threshold and not self.in_position:
                self.execute_trade('buy', current_price, confidence)
        
        # Eğer sonda pozisyon varsa kapat
        if self.in_position:
            final_price = test_df['close'].iloc[-1]
            self.execute_trade('sell', final_price, 0.5)
        
        # Performans analizi
        return self.calculate_performance_metrics(forced_sell_counter)
    
    def calculate_performance_metrics(self, forced_sell_counter: int) -> Dict:
        """
        Detaylı performans metriklerini hesapla
        """
        final_portfolio_value = self.capital
        
        # Temel metrikler
        total_return_pct = ((final_portfolio_value / self.initial_capital) - 1) * 100
        
        # İşlem analizi
        buy_trades = [t for t in self.trades if t['type'] == 'buy']
        sell_trades = [t for t in self.trades if t['type'] == 'sell']
        
        profitable_trades = 0
        total_profit = 0
        total_loss = 0
        hold_periods = []
        
        for sell_trade in sell_trades:
            if 'profit_loss' in sell_trade:
                profit_loss = sell_trade['profit_loss']
                if profit_loss > 0:
                    profitable_trades += 1
                    total_profit += profit_loss
                else:
                    total_loss += abs(profit_loss)
                    
                hold_periods.append(sell_trade['hold_period'])
        
        total_trades = len(sell_trades)
        win_rate = (profitable_trades / total_trades * 100) if total_trades > 0 else 0
        
        # Portfolio metrik'leri
        portfolio_values = pd.Series(self.portfolio_history)
        returns = portfolio_values.pct_change().dropna()
        
        # Max drawdown
        rolling_max = portfolio_values.cummax()
        drawdown = (portfolio_values - rolling_max) / rolling_max
        max_drawdown_pct = drawdown.min() * 100
        
        # Sharpe ratio
        if len(returns) > 1 and returns.std() > 0:
            sharpe_ratio = (returns.mean() / returns.std()) * np.sqrt(252 * 24)  # Annualized
        else:
            sharpe_ratio = 0
        
        # Ortalama tutuş süresi
        avg_hold_period = np.mean(hold_periods) if hold_periods else 0
        
        # Profit factor
        profit_factor = total_profit / total_loss if total_loss > 0 else np.inf
        
        # Confidence analizi
        buy_confidences = [t['confidence'] for t in buy_trades]
        avg_buy_confidence = np.mean(buy_confidences) if buy_confidences else 0
        
        # Sonuçları yazdır
        print("\n" + "="*60)
        print("🎯 GELİŞMİŞ BACKTESTING SONUÇLARI")
        print("="*60)
        
        print(f"💰 Başlangıç Sermayesi:     ${self.initial_capital:,.2f}")
        print(f"💰 Final Sermayesi:         ${final_portfolio_value:,.2f}")
        print(f"📈 Toplam Getiri:           {total_return_pct:+.2f}%")
        print(f"📉 Maksimum Düşüş:          {max_drawdown_pct:.2f}%")
        print(f"⚡ Sharpe Oranı:            {sharpe_ratio:.2f}")
        
        print(f"\n📊 İŞLEM İSTATİSTİKLERİ:")
        print(f"🔢 Toplam İşlem:            {total_trades}")
        print(f"✅ Karlı İşlem:             {profitable_trades} ({win_rate:.1f}%)")
        print(f"❌ Zararlı İşlem:           {total_trades - profitable_trades}")
        print(f"⏱️  Ortalama Tutma:          {avg_hold_period:.1f} saat")
        print(f"⏰ Zorla Satışlar:          {forced_sell_counter}")
        
        print(f"\n💡 KAR/ZARAR ANALİZİ:")
        print(f"💚 Toplam Kar:              ${total_profit:,.2f}")
        print(f"💔 Toplam Zarar:            ${total_loss:,.2f}")
        print(f"🎯 Profit Factor:           {profit_factor:.2f}")
        print(f"🧠 Ortalama Confidence:     {avg_buy_confidence:.3f}")
        
        print("="*60)
        
        return {
            'total_return_pct': total_return_pct,
            'final_value': final_portfolio_value,
            'max_drawdown_pct': max_drawdown_pct,
            'sharpe_ratio': sharpe_ratio,
            'total_trades': total_trades,
            'win_rate': win_rate,
            'profit_factor': profit_factor,
            'avg_hold_period': avg_hold_period,
            'avg_confidence': avg_buy_confidence,
            'forced_sells': forced_sell_counter,
            'portfolio_history': self.portfolio_history,
            'trades': self.trades
        }

def run_walk_forward_analysis(data_path: str, models_dir: str, 
                            window_size: int = 2000, step_size: int = 500) -> List[Dict]:
    """
    Walk-forward analizi yapar
    
    :param data_path: İşlenmiş veri dosyası yolu
    :param models_dir: Model dizini
    :param window_size: Eğitim pencere boyutu
    :param step_size: İleri adım boyutu
    """
    print("🔄 Walk-forward analizi başlatılıyor...")
    
    # Veri yükle
    df = pd.read_csv(data_path)
    features_to_exclude = ['timestamp', 'datetime', 'target']
    X = df.drop(columns=features_to_exclude)
    y = df['target']
    
    results = []
    
    # Walk-forward döngüsü
    for start_idx in range(0, len(df) - window_size - step_size, step_size):
        end_idx = start_idx + window_size
        test_start_idx = end_idx
        test_end_idx = min(test_start_idx + step_size, len(df))
        
        print(f"📊 Window {len(results)+1}: Train[{start_idx}:{end_idx}], Test[{test_start_idx}:{test_end_idx}]")
        
        # Eğitim ve test setleri
        X_train = X.iloc[start_idx:end_idx]
        y_train = y.iloc[start_idx:end_idx]
        X_test = X.iloc[test_start_idx:test_end_idx]
        y_test = y.iloc[test_start_idx:test_end_idx]
        
        # Bu segment için hızlı model eğitimi
        from sklearn.preprocessing import StandardScaler
        import xgboost as xgb
        
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)
        
        # Hızlı XGBoost modeli
        model = xgb.XGBClassifier(
            n_estimators=100,
            max_depth=4,
            learning_rate=0.1,
            random_state=42
        )
        
        model.fit(X_train_scaled, y_train)
        
        # Tahminler
        predictions = model.predict(X_test_scaled)
        probabilities = model.predict_proba(X_test_scaled)[:, 1]
        
        # Bu segment için backtesting
        segment_df = df.iloc[test_start_idx:test_end_idx].copy()
        
        # Basit backtest (hızlı hesaplama için)
        signals = predictions
        prices = segment_df['close'].values
        
        # Basit getiri hesaplama
        portfolio_value = 10000
        for i in range(len(signals)-1):
            if signals[i] == 1:  # Buy signal
                # 12 saat sonra sat
                hold_end = min(i + 12, len(prices)-1)
                return_pct = (prices[hold_end] - prices[i]) / prices[i]
                portfolio_value *= (1 + return_pct * 0.98)  # İşlem maliyeti dahil
        
        segment_return = (portfolio_value / 10000 - 1) * 100
        
        results.append({
            'window': len(results) + 1,
            'train_period': f"{start_idx}-{end_idx}",
            'test_period': f"{test_start_idx}-{test_end_idx}",
            'return_pct': segment_return,
            'signals': sum(signals),
            'avg_confidence': np.mean(probabilities)
        })
        
        print(f"  📈 Return: {segment_return:+.2f}%, Signals: {sum(signals)}")
    
    # Sonuçları özetle
    print(f"\n🔄 WALK-FORWARD ANALİZİ SONUÇLARI:")
    print(f"📊 Toplam Window: {len(results)}")
    
    if results:
        avg_return = np.mean([r['return_pct'] for r in results])
        std_return = np.std([r['return_pct'] for r in results])
        positive_windows = sum(1 for r in results if r['return_pct'] > 0)
        
        print(f"📈 Ortalama Return: {avg_return:+.2f}%")
        print(f"📊 Standart Sapma: {std_return:.2f}%")
        print(f"✅ Pozitif Window: {positive_windows}/{len(results)} ({positive_windows/len(results)*100:.1f}%)")
    
    return results

def main():
    """
    Ana fonksiyon - gelişmiş backtesting çalıştır
    """
    # Model dosyaları
    models_dir = 'models'
    processed_dir = 'data/processed'
    
    # Gelişmiş model dosyaları
    advanced_model_path = os.path.join(models_dir, 'advanced_xgb_model.joblib')
    advanced_scaler_path = os.path.join(models_dir, 'advanced_scaler.joblib')
    
    try:
        # Test dosyasını bul
        test_files = [f for f in os.listdir(processed_dir) if f.endswith('_advanced_test_set.csv')]
        if test_files:
            test_data_path = os.path.join(processed_dir, test_files[0])
        else:
            # Fallback: normal test set
            test_files = [f for f in os.listdir(processed_dir) if f.endswith('_test_set.csv')]
            test_data_path = os.path.join(processed_dir, test_files[0])
            advanced_model_path = os.path.join(models_dir, 'xgb_model.joblib')
            advanced_scaler_path = os.path.join(models_dir, 'scaler.joblib')
        
        print(f"📂 Test dosyası: {test_data_path}")
        print(f"🤖 Model: {advanced_model_path}")
        
        # Backtester oluştur
        backtester = AdvancedBacktester(
            initial_capital=10000.0,
            transaction_cost=0.001
        )
        
        # Gelişmiş backtesting çalıştır
        results = backtester.run_advanced_backtest(
            model_path=advanced_model_path,
            scaler_path=advanced_scaler_path,
            test_data_path=test_data_path,
            stop_loss_pct=0.02,       # 2% stop-loss
            take_profit_pct=0.05,     # 5% take-profit
            max_hold_period=24,       # Max 24 saat tutma
            confidence_threshold=0.6, # Min %60 confidence
            risk_per_trade=0.05       # İşlem başına %5 risk
        )
        
        # Walk-forward analizi (opsiyonel - yavaş)
        print(f"\n🤔 Walk-forward analizi çalıştırılsın mı? (y/n)")
        # Otomatik olarak hayır diyelim, manuel çalıştırılabilir
        # run_walkforward = input().lower().startswith('y')
        run_walkforward = False
        
        if run_walkforward:
            # Feature dosyasını bul
            feature_files = [f for f in os.listdir(processed_dir) if f.endswith('_features.csv')]
            if feature_files:
                feature_path = os.path.join(processed_dir, feature_files[0])
                wf_results = run_walk_forward_analysis(feature_path, models_dir)
        
    except Exception as e:
        print(f"❌ Hata: {e}")

if __name__ == '__main__':
    main()
