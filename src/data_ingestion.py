import os
import ccxt
import pandas as pd
from datetime import datetime, timezone

def fetch_ohlcv(symbol='BTC/USDT', timeframe='1h', start_date='2022-01-01'):
    """
    Fetches historical OHLCV data from Binance.

    :param symbol: The trading pair symbol (e.g., 'BTC/USDT').
    :param timeframe: The timeframe for the data (e.g., '1h', '4h', '1d').
    :param start_date: The start date in 'YYYY-MM-DD' format.
    :return: The path to the saved CSV file.
    """
    # Initialize the exchange
    exchange = ccxt.kucoin({
        'rateLimit': 1200,
        'enableRateLimit': True
    })

    # Convert start_date string to milliseconds timestamp
    start_datetime = datetime.strptime(start_date, '%Y-%m-%d').replace(tzinfo=timezone.utc)
    since = int(start_datetime.timestamp() * 1000)

    # --- Fetch data ---
    all_ohlcv = []
    while True:
        try:
            ohlcv = exchange.fetch_ohlcv(symbol, timeframe, since)
            if len(ohlcv) == 0:
                break
            all_ohlcv.extend(ohlcv)
            since = ohlcv[-1][0] + 1  # Get the timestamp of the last record + 1ms
        except Exception as e:
            print(f"An error occurred: {e}")
            break

    if not all_ohlcv:
        print("No data was downloaded. Exiting.")
        return None

    # --- Process and save data ---
    # Create a pandas DataFrame
    df = pd.DataFrame(all_ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms')

    # Ensure data/raw directory exists
    output_dir = 'data/raw'
    os.makedirs(output_dir, exist_ok=True)

    # Generate filename
    filename = f"{symbol.replace('/', '_')}_{timeframe}_{start_date}.csv"
    filepath = os.path.join(output_dir, filename)

    # Save to CSV
    df.to_csv(filepath, index=False)
    print(f"Data saved to {filepath}")
    return filepath

if __name__ == '__main__':
    # Example usage:
    print("Starting data ingestion...")
    fetch_ohlcv(symbol='BTC/USDT', timeframe='1h', start_date='2023-01-01')
    print("Data ingestion finished.")
