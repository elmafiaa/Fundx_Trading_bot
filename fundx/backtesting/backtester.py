import pandas as pd
from datetime import datetime

# Import our custom modules
from fundx.core.exchange import BinanceConnector
from fundx.core.analysis import AnalysisEngine
from fundx.core.management import TradeManager
from fundx.core.risk import RiskManager

class Backtester:
    """
    Orchestrates the backtesting of a trading strategy.
    """
    def __init__(self, config: dict):
        self.config = config
        self.initial_equity = config.get('initial_equity', 10000)
        self.equity = self.initial_equity
        self.open_trade = None
        self.trade_history = []

        self.connector = BinanceConnector(mock=True)
        self.analysis_engine = AnalysisEngine()
        self.trade_manager = TradeManager(config)
        self.risk_manager = RiskManager(config)

    def resample_df(self, df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
        """Resamples a dataframe to a larger timeframe."""
        df = df.set_index('timestamp')
        resampled_df = df.resample(timeframe).agg({
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        })
        return resampled_df.dropna().reset_index()

    def run(self, symbol: str):
        print(f"--- Starting Backtest for {symbol} ---")
        print(f"Initial Equity: ${self.initial_equity:,.2f}")

        # 1. Load and prepare data correctly
        # Load enough data to create ~200 1h candles (200 * 12 = 2400) + buffer
        df_5m_raw = self.connector.fetch_ohlcv(symbol, limit=3000)
        if df_5m_raw.empty:
            print("Could not load data. Aborting backtest.")
            return

        # Correctly resample data for MTF, using updated aliases
        df_15m_raw = self.resample_df(df_5m_raw, '15min')
        df_1h_raw = self.resample_df(df_5m_raw, '1h')

        df_5m = self.analysis_engine.calculate_indicators(df_5m_raw)
        df_15m = self.analysis_engine.calculate_indicators(df_15m_raw)
        df_1h = self.analysis_engine.calculate_indicators(df_1h_raw)

        print(f"Data loaded. 5m: {len(df_5m)} candles, 15m: {len(df_15m)} candles, 1h: {len(df_1h)} candles.")

        # Main loop
        for i in range(1, len(df_5m)):
            if self.open_trade:
                self.manage_open_trade(df_5m.iloc[i])

            if not self.open_trade:
                current_time = df_5m.iloc[i]['timestamp']
                hist_5m = df_5m[df_5m['timestamp'] <= current_time]
                hist_15m = df_15m[df_15m['timestamp'] <= current_time]
                hist_1h = df_1h[df_1h['timestamp'] <= current_time]

                if hist_15m.empty or hist_1h.empty: continue

                mtf_data = {'1h': hist_1h, '15m': hist_15m, '5m': hist_5m}

                if not self.analysis_engine.run_mtf_filters(mtf_data): continue
                if not self.risk_manager.can_open_new_trade(symbol, 0, hist_5m.iloc[-1]['ADX_14'], hist_5m.iloc[-1]['CHOP_14']): continue

                signal = self.analysis_engine.run_voting_system(hist_5m)

                if signal == "BUY":
                    self.open_new_trade(symbol, hist_5m.iloc[-1])

        print("\n--- Backtest Finished ---")
        self.generate_report()

    def open_new_trade(self, symbol, candle):
        entry_price = candle['close']
        atr = candle['ATR_14']
        levels = self.trade_manager.calculate_sl_tp(entry_price, atr)
        sl_price = levels['sl']
        position_size_quote = self.trade_manager.calculate_position_size(self.equity, entry_price, sl_price)

        if position_size_quote <= 0: return

        asset_quantity = position_size_quote / entry_price

        self.open_trade = {
            "symbol": symbol, "entry_price": entry_price, "sl": sl_price,
            "tp1": levels['tp1'], "tp2": levels['tp2'],
            "initial_quantity": asset_quantity, "remaining_quantity": asset_quantity,
            "tp1_hit": False, "tp2_hit": False,
            "trailing_sl_base": entry_price,
            "entry_time": candle['timestamp'], "status": "open"
        }
        print(f"\n{candle['timestamp']}: --- OPENED BUY --- | Price: {entry_price:.2f} | Size: ${position_size_quote:.2f} | SL: {sl_price:.2f}")

    def manage_open_trade(self, candle):
        trade = self.open_trade
        if candle['high'] > trade['trailing_sl_base']:
            trade['trailing_sl_base'] = candle['high']

        if candle['low'] <= trade['sl']:
            self.close_trade_portion(trade, trade['sl'], candle['timestamp'], "SL_HIT", trade['remaining_quantity'])
            return

        if not trade['tp1_hit'] and candle['high'] >= trade['tp1']:
            self.close_trade_portion(trade, trade['tp1'], candle['timestamp'], "TP1_HIT", trade['initial_quantity'] * 0.30)
            trade['tp1_hit'] = True
            trade['sl'] = trade['entry_price']

        if trade['tp1_hit'] and not trade['tp2_hit'] and candle['high'] >= trade['tp2']:
            self.close_trade_portion(trade, trade['tp2'], candle['timestamp'], "TP2_HIT", trade['initial_quantity'] * 0.40)
            trade['tp2_hit'] = True

        if trade['tp2_hit']:
            trailing_sl_price = trade['trailing_sl_base'] - (candle['ATR_14'] * 1.5)
            if candle['low'] <= trailing_sl_price:
                self.close_trade_portion(trade, trailing_sl_price, candle['timestamp'], "TRAIL_SL_HIT", trade['remaining_quantity'])

    def close_trade_portion(self, trade, exit_price, exit_time, reason, quantity_to_close):
        pnl_quote = (exit_price - trade['entry_price']) * quantity_to_close
        fee = (quantity_to_close * exit_price) * 0.001
        self.equity += (pnl_quote - fee)

        trade['remaining_quantity'] -= quantity_to_close

        self.trade_history.append({
            'entry_price': trade['entry_price'], 'exit_price': exit_price,
            'pnl_quote': pnl_quote, 'reason': reason, 'time': exit_time
        })

        print(f"{exit_time}: --- PARTIAL CLOSE ({reason}) --- | Price: {exit_price:.2f} | PnL: ${pnl_quote:.2f} | Equity: ${self.equity:,.2f}")

        if trade['remaining_quantity'] < 0.00001:
            self.open_trade = None
            print(f"--- TRADE FULLY CLOSED ---")

    def generate_report(self):
        print("\n--- Backtest Report ---")
        print(f"Ending Equity: ${self.equity:,.2f}")
        pnl = self.equity - self.initial_equity
        pnl_percent = (pnl / self.initial_equity) * 100
        print(f"Total PnL: ${pnl:.2f} ({pnl_percent:.2f}%)")

        total_closures = len(self.trade_history)
        if total_closures == 0: print("No trades were executed."); return

        wins = sum(1 for t in self.trade_history if t['pnl_quote'] > 0)
        print(f"Total Partial Closures: {total_closures}")
        print(f"Winning Closures: {wins} ({ (wins/total_closures)*100 if total_closures > 0 else 0 :.2f}%)")

if __name__ == '__main__':
    backtest_config = {
        'initial_equity': 10000, 'risk_per_trade': 0.5, 'max_positions': 1,
        'max_daily_loss_percent': 1.5, 'atr_sl_multiplier': 1.8,
        'tp1_atr_multiplier': 1.0, 'tp2_atr_multiplier': 1.8,
    }
    backtester = Backtester(backtest_config)
    backtester.run(symbol='BTC/USDT')
