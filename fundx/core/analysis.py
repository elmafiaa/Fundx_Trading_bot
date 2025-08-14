import pandas as pd
import pandas_ta as ta
from typing import Dict

class AnalysisEngine:
    """
    Performs technical analysis on the given market data.
    - Calculates various technical indicators.
    - Applies multi-timeframe (MTF) filtering.
    - Implements the dynamic voting system to generate signals.
    """

    def __init__(self):
        """
        Initializes the AnalysisEngine. Does not hold state.
        """
        pass

    def calculate_indicators(self, ohlcv_df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculates and appends all required technical indicators to the DataFrame.
        """
        if ohlcv_df.empty:
            raise ValueError("OHLCV DataFrame cannot be empty.")

        df = ohlcv_df.copy()

        # Add all indicators using pandas_ta
        df.ta.ema(length=9, append=True, col_names=('EMA_9',))
        df.ta.ema(length=50, append=True, col_names=('EMA_50',))
        df.ta.ema(length=200, append=True, col_names=('EMA_200',))
        df.ta.rsi(length=14, append=True, col_names=('RSI_14',))
        df.ta.macd(fast=12, slow=26, signal=9, append=True, col_names=('MACD_12_26_9', 'MACDh_12_26_9', 'MACDs_12_26_9'))
        df.ta.stoch(k=14, d=3, smooth_k=3, append=True, col_names=('STOCHk_14_3_3', 'STOCHd_14_3_3'))
        df.ta.bbands(length=20, std=2, append=True, col_names=('BBL_20_2.0', 'BBM_20_2.0', 'BBU_20_2.0', 'BBB_20_2.0', 'BBP_20_2.0'))
        df.ta.atr(length=14, append=True, col_names=('ATR_14',))
        df.ta.adx(length=14, append=True, col_names=('ADX_14', 'DMP_14', 'DMN_14'))
        df.ta.ichimoku(tenkan=9, kijun=26, senkou=52, append=True, col_names=('ISA_9_26_52', 'ISB_9_26_52', 'ITS_9_26_52', 'IKS_9_26_52', 'ICS_9_26_52'))
        df.ta.vortex(append=True, col_names=('VTX_14', 'VTM_14'))
        df.ta.willr(length=14, append=True, col_names=('WILLR_14',))
        df.ta.chop(length=14, append=True, col_names=('CHOP_14',))

        # Add custom candlestick patterns
        df['BEARISH_ENGULFING'] = self.is_bearish_engulfing(df)

        df.dropna(inplace=True)
        df.reset_index(drop=True, inplace=True)
        return df

    def is_bearish_engulfing(self, df: pd.DataFrame) -> pd.Series:
        """
        Detects a Bearish Engulfing candlestick pattern.
        Condition: The current candle is bearish, the previous is bullish,
                   and the current body engulfs the previous body.
        """
        prev_open = df['open'].shift(1)
        prev_close = df['close'].shift(1)

        is_current_bearish = df['close'] < df['open']
        is_previous_bullish = prev_close > prev_open
        does_engulf = (df['open'] > prev_close) & (df['close'] < prev_open)

        return is_current_bearish & is_previous_bullish & does_engulf

    def run_mtf_filters(self, dataframes: Dict[str, pd.DataFrame]) -> bool:
        """
        Runs all multi-timeframe filtering rules.

        :param dataframes: A dictionary of DataFrames for different timeframes.
                           e.g., {'1h': df_1h, '15m': df_15m, '5m': df_5m}
        :return: True if all filters pass, False otherwise.
        """
        # --- 1-hour Filter ---
        df_1h = dataframes.get('1h')
        if df_1h is None or df_1h.empty: return False
        last_1h = df_1h.iloc[-1]

        ema200_slope = df_1h['EMA_200'].diff().iloc[-1]

        if not (last_1h['close'] > last_1h['EMA_200'] and ema200_slope >= 0 and last_1h['RSI_14'] >= 45):
            print("Filter fail (1h): Did not meet trend conditions.")
            return False

        # --- 15-minute Filter ---
        df_15m = dataframes.get('15m')
        if df_15m is None or df_15m.empty: return False

        # Check last 3 candles for bearish engulfing
        if df_15m['BEARISH_ENGULFING'].tail(3).any():
            print("Filter fail (15m): Recent bearish engulfing pattern detected.")
            return False

        print("All MTF filters passed.")
        return True

    def get_market_state(self, df_5m: pd.DataFrame) -> str:
        """
        Determines the market state (trending or ranging) from the 5m timeframe.
        """
        last_adx = df_5m['ADX_14'].iloc[-1]
        last_chop = df_5m['CHOP_14'].iloc[-1]

        # These thresholds are examples and should be optimized.
        if last_adx > 25:
            return "trending"
        elif last_chop > 61.8: # Fibonacci level
             return "ranging"
        else:
            return "choppy" # Or "undecided"

    def run_voting_system(self, df_5m: pd.DataFrame) -> str:
        """
        Runs the dynamic voting system on the 5m timeframe data.
        This is a placeholder for the complex voting logic.
        """
        market_state = self.get_market_state(df_5m)
        score = 0
        last_candle = df_5m.iloc[-1]

        # Define weights based on market state
        trending_weights = {'EMA': 3, 'MACD': 2, 'RSI': 1}
        ranging_weights = {'RSI': 3, 'STOCH': 2, 'BBANDS': 1}

        if market_state == "trending":
            # Example vote: Is price above short-term EMA?
            if last_candle['close'] > last_candle['EMA_9']:
                score += trending_weights['EMA']
            # Add other trending indicator votes...

        elif market_state == "ranging":
            # Example vote: Is RSI not overbought?
            if last_candle['RSI_14'] < 70:
                score += ranging_weights['RSI']
            # Add other ranging indicator votes...

        # This is a simplified placeholder. A real implementation would be more complex.
        VOTE_THRESHOLD = 3
        if score >= VOTE_THRESHOLD:
            return "BUY"
        else:
            return "HOLD"


if __name__ == '__main__':
    # This block is for testing the AnalysisEngine
    from exchange import BinanceConnector

    print("--- Testing Full AnalysisEngine ---")

    engine = AnalysisEngine()
    mock_connector = BinanceConnector(mock=True)

    # 1. Prepare data for all timeframes
    df_5m_raw = mock_connector.fetch_ohlcv('BTC/USDT', limit=250)
    df_15m_raw = mock_connector.fetch_ohlcv('BTC/USDT', limit=250) # In reality, this would be 15m data
    df_1h_raw = mock_connector.fetch_ohlcv('BTC/USDT', limit=250) # In reality, this would be 1h data

    if not df_5m_raw.empty:
        # 2. Calculate indicators for each timeframe
        df_5m = engine.calculate_indicators(df_5m_raw)
        df_15m = engine.calculate_indicators(df_15m_raw)
        df_1h = engine.calculate_indicators(df_1h_raw)

        print(f"\nDataFrames prepared. 5m shape: {df_5m.shape}, 15m shape: {df_15m.shape}, 1h shape: {df_1h.shape}")

        # 3. Run MTF Filters
        print("\n--- Testing MTF Filters ---")
        mtf_data = {'1h': df_1h, '15m': df_15m, '5m': df_5m}
        filters_passed = engine.run_mtf_filters(mtf_data)
        print(f"MTF Filters result: {'PASS' if filters_passed else 'FAIL'}")

        # 4. Run Voting System
        if filters_passed:
            print("\n--- Testing Voting System ---")
            signal = engine.run_voting_system(df_5m)
            print(f"Voting system result: {signal}")

    else:
        print("Could not fetch mock data for testing.")

    print("\n--- Test complete ---")
