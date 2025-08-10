import os
import pandas as pd
import pandas_ta as ta
import numpy as np

def create_features(raw_data_path, processed_data_path):
    """
    Reads raw OHLCV data, engineers features and a target variable,
    and saves the processed data.

    :param raw_data_path: Path to the raw data CSV file.
    :param processed_data_path: Path to save the processed data CSV file.
    """
    print(f"Loading raw data from {raw_data_path}...")
    df = pd.read_csv(raw_data_path)

    # --- Feature Engineering using pandas-ta ---
    print("Adding technical indicators...")
    # Simple Moving Averages
    df.ta.sma(length=20, append=True)
    df.ta.sma(length=50, append=True)

    # Exponential Moving Averages
    df.ta.ema(length=20, append=True)
    df.ta.ema(length=50, append=True)

    # Relative Strength Index (RSI)
    df.ta.rsi(append=True)

    # Moving Average Convergence Divergence (MACD)
    df.ta.macd(append=True)

    # Bollinger Bands
    df.ta.bbands(append=True)

    # --- Create Target Variable ---
    print("Creating target variable...")
    future_window = 12  # 12 hours
    price_threshold = 0.02  # 2% increase

    # Calculate future close price
    df['future_close'] = df['close'].shift(-future_window)

    # Create the target: 1 if price increases by threshold, 0 otherwise
    df['target'] = np.where(
        (df['future_close'] / df['close']) - 1 > price_threshold,
        1,
        0
    )

    # --- Finalize Data ---
    print("Cleaning data...")
    # Drop rows with NaN values (from indicators and target lookahead)
    df.dropna(inplace=True)

    # Drop the helper 'future_close' column
    df.drop(columns=['future_close'], inplace=True)

    # Cast target to integer
    df['target'] = df['target'].astype(int)

    # Ensure the output directory exists
    os.makedirs(os.path.dirname(processed_data_path), exist_ok=True)

    # Save the processed data
    df.to_csv(processed_data_path, index=False)
    print(f"Processed data saved to {processed_data_path}")
    print(f"Data shape: {df.shape}")
    print(f"Target distribution:\n{df['target'].value_counts(normalize=True)}")


if __name__ == '__main__':
    # Find the first CSV file in the data/raw directory
    raw_dir = 'data/raw'
    try:
        raw_filename = [f for f in os.listdir(raw_dir) if f.endswith('.csv')][0]
        raw_filepath = os.path.join(raw_dir, raw_filename)

        # Define the output path
        processed_filename = raw_filename.replace('.csv', '_features.csv')
        processed_filepath = os.path.join('data/processed', processed_filename)

        create_features(raw_filepath, processed_filepath)

    except IndexError:
        print(f"Error: No CSV file found in the '{raw_dir}' directory.")
        print("Please run the data ingestion script first.")
