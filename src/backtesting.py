import os
import pandas as pd
import numpy as np
import joblib

def run_backtest(model_path, scaler_path, test_data_path):
    """
    Runs a backtest simulation on the test data using the trained model.

    :param model_path: Path to the trained model file.
    :param scaler_path: Path to the fitted scaler file.
    :param test_data_path: Path to the test data CSV file.
    """
    print("--- Starting Backtest ---")

    # --- Load Artifacts and Data ---
    print("Loading model, scaler, and test data...")
    try:
        model = joblib.load(model_path)
        scaler = joblib.load(scaler_path)
        test_df = pd.read_csv(test_data_path)
    except FileNotFoundError as e:
        print(f"Error loading files: {e}")
        print("Please ensure model training has been completed successfully.")
        return

    features_to_exclude = ['timestamp', 'datetime', 'target']
    # Ensure all feature columns are present, even if some were dropped during feature eng
    feature_columns = [col for col in test_df.columns if col not in features_to_exclude]
    X_test = test_df[feature_columns]

    # --- Predict Signals ---
    print("Generating trading signals from the model...")
    X_test_scaled = scaler.transform(X_test)
    predictions = model.predict(X_test_scaled)

    # --- Backtesting Simulation ---
    print("Running simulation...")
    initial_capital = 10000.0
    capital = initial_capital
    position_size = 0.0
    portfolio_history = []
    trades = []

    transaction_cost = 0.001  # 0.1%
    hold_period = 12 # Hold for 12 hours after a buy signal

    in_position = False
    sell_at_index = -1

    for i in range(len(test_df)):
        current_price = test_df['close'].iloc[i]
        signal = predictions[i]

        # --- Trading Logic ---
        # Check if it's time to sell
        if in_position and i >= sell_at_index:
            capital += position_size * current_price * (1 - transaction_cost)
            trades.append({'type': 'sell', 'price': current_price, 'capital': capital})
            position_size = 0
            in_position = False

        # Check for a new buy signal
        if not in_position and signal == 1:
            buy_amount = capital # Invest all available capital
            position_size = (buy_amount * (1 - transaction_cost)) / current_price
            capital = 0
            in_position = True
            sell_at_index = i + hold_period
            trades.append({'type': 'buy', 'price': current_price, 'capital': capital})

        # Update portfolio value
        current_portfolio_value = capital + (position_size * current_price)
        portfolio_history.append(current_portfolio_value)

    # If still in position at the end, liquidate at the last price
    if in_position:
        last_price = test_df['close'].iloc[-1]
        capital += position_size * last_price * (1 - transaction_cost)
        trades.append({'type': 'sell', 'price': last_price, 'capital': capital})

    final_portfolio_value = capital

    # --- Performance Metrics ---
    print("--- Backtest Results ---")

    # 1. Total Return
    total_return_pct = ((final_portfolio_value / initial_capital) - 1) * 100
    print(f"Total Return: {total_return_pct:.2f}%")
    print(f"Initial Capital: ${initial_capital:,.2f}")
    print(f"Final Capital: ${final_portfolio_value:,.2f}")

    # 2. Win Rate
    wins = 0
    losses = 0
    for i in range(0, len(trades) - 1, 2): # Step through buy-sell pairs
        if trades[i]['type'] == 'buy' and (i + 1) < len(trades) and trades[i+1]['type'] == 'sell':
            if trades[i+1]['price'] > trades[i]['price']:
                wins += 1
            else:
                losses += 1
    total_trades = wins + losses
    win_rate = (wins / total_trades) * 100 if total_trades > 0 else 0
    print(f"Win Rate: {win_rate:.2f}% ({wins} wins / {total_trades} total trades)")

    # 3. Max Drawdown
    portfolio_values = pd.Series(portfolio_history)
    rolling_max = portfolio_values.cummax()
    drawdown = (portfolio_values - rolling_max) / rolling_max
    max_drawdown_pct = drawdown.min() * 100
    print(f"Max Drawdown: {max_drawdown_pct:.2f}%")

    # 4. Sharpe Ratio (annualized)
    returns = portfolio_values.pct_change().dropna()
    # Assuming hourly data, 252 trading days, 24 hours
    annualization_factor = np.sqrt(252 * 24)
    sharpe_ratio = (returns.mean() / returns.std()) * annualization_factor if returns.std() != 0 else 0
    print(f"Annualized Sharpe Ratio: {sharpe_ratio:.2f}")
    print("------------------------")

if __name__ == '__main__':
    models_dir = 'models'
    processed_dir = 'data/processed'

    model_filepath = os.path.join(models_dir, 'xgb_model.joblib')
    scaler_filepath = os.path.join(models_dir, 'scaler.joblib')

    try:
        # Find the test set file
        test_filename = [f for f in os.listdir(processed_dir) if f.endswith('_test_set.csv')][0]
        test_filepath = os.path.join(processed_dir, test_filename)

        run_backtest(model_filepath, scaler_filepath, test_filepath)

    except IndexError:
        print(f"Error: No test set file found in '{processed_dir}'.")
        print("Please run the model training script first.")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
