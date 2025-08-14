import ccxt
import pandas as pd
import os

class BinanceConnector:
    """
    Handles all communication with the Binance exchange.
    Can operate in live or mock mode.
    - Connects to the exchange
    - Fetches historical data
    - Manages WebSocket connections (to be implemented)
    """
    def __init__(self, api_key=None, secret=None, mock=False):
        """
        Initializes the CCXT Binance client.

        :param mock: If True, the connector will use mock data instead of live data.
        """
        self.mock = mock
        self.exchange = None

        if not self.mock:
            try:
                self.exchange = ccxt.binance({
                    'apiKey': api_key,
                    'secret': secret,
                    'options': {
                        'adjustForTimeDifference': True,
                    },
                })
                print("Successfully connected to Binance (Live Mode).")
            except Exception as e:
                print(f"Error connecting to Binance: {e}")
        else:
            print("Initialized in Mock Mode. Data will be read from CSV.")

    def fetch_ohlcv(self, symbol: str, timeframe: str = '5m', limit: int = 100) -> pd.DataFrame:
        """
        Fetches historical OHLCV data for a given symbol.
        In mock mode, it reads from 'mock_ohlcv.csv'.

        :param symbol: The trading pair symbol (e.g., 'BTC/USDT').
        :param timeframe: The timeframe to fetch (e.g., '1m', '5m', '1h').
        :param limit: The number of candles to fetch.
        :return: A pandas DataFrame with OHLCV data, or an empty DataFrame on error.
        """
        if self.mock:
            try:
                # In mock mode, read from the CSV file
                script_dir = os.path.dirname(__file__)
                file_path = os.path.join(script_dir, 'mock_ohlcv.csv')
                df = pd.read_csv(file_path)
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                print(f"Mock data for {symbol} loaded successfully.")
                return df.tail(limit) # Return the last 'limit' rows
            except FileNotFoundError:
                print(f"Error: Mock data file not found at {file_path}")
                return pd.DataFrame()
            except Exception as e:
                print(f"Error reading mock data file: {e}")
                return pd.DataFrame()

        # --- Live Mode Logic ---
        if not self.exchange:
            print("Exchange not connected.")
            return pd.DataFrame()

        try:
            # Fetch data from exchange
            ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)

            # Convert to pandas DataFrame
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])

            # Convert timestamp to a readable datetime format
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')

            return df
        except ccxt.NetworkError as e:
            print(f"Network error fetching OHLCV for {symbol}: {e}")
            return pd.DataFrame()
        except ccxt.ExchangeError as e:
            print(f"Exchange error fetching OHLCV for {symbol}: {e}")
            return pd.DataFrame()
        except Exception as e:
            print(f"An unexpected error occurred fetching OHLCV for {symbol}: {e}")
            return pd.DataFrame()

if __name__ == '__main__':
    # --- Testing BinanceConnector in Mock Mode ---
    print("--- Testing BinanceConnector in Mock Mode ---")
    # We pass mock=True to use the CSV file
    mock_connector = BinanceConnector(mock=True)

    if mock_connector:
        print("\nFetching OHLCV data for BTC/USDT from mock file...")
        btc_df = mock_connector.fetch_ohlcv('BTC/USDT', timeframe='5m', limit=5)

        if not btc_df.empty:
            print("Successfully fetched mock data:")
            print(btc_df)
        else:
            print("Failed to fetch mock data.")
    print("\n--- Mock Test complete ---")
