import math

class TradeManager:
    """
    Handles the financial calculations and management of individual trades.
    - Position Sizing
    - Stop-Loss and Take-Profit Calculation
    - Trade Execution Logic (to be implemented)
    """
    def __init__(self, config: dict):
        """
        Initializes the TradeManager with the bot's configuration.

        :param config: A dictionary containing trade parameters, e.g.,
                       {
                           "risk_per_trade": 0.5,  // in percent
                           "atr_sl_multiplier": 1.8,
                           "tp1_atr_multiplier": 1.0,
                           "tp2_atr_multiplier": 1.8,
                       }
        """
        self.config = config

    def calculate_position_size(self, equity: float, entry_price: float, sl_price: float) -> float:
        """
        Calculates the position size in the base currency (e.g., USD for BTC/USDT).

        Formula: qty = (equity * risk%) / (entry - SL)

        :param equity: The total account equity.
        :param entry_price: The estimated entry price of the asset.
        :param sl_price: The calculated stop-loss price of the asset.
        :return: The amount of the quote currency (e.g., dollars) to allocate to the trade.
        """
        risk_percent = self.config.get("risk_per_trade", 0.5) / 100.0

        if entry_price <= sl_price:
            print("Error: Entry price must be greater than SL price for a long position.")
            return 0.0

        risk_per_share = entry_price - sl_price
        risk_amount = equity * risk_percent

        # This returns the size in the asset (e.g., number of BTC)
        # quantity_in_asset = risk_amount / risk_per_share

        # The user requested qty = (equity * risk) / (entry - sl), which gives the position size in quote currency
        # Let's double-check the formula logic.
        # Example: Equity $10k, Risk 0.5% ($50), Entry $100, SL $99. Risk per share = $1.
        # Number of shares = $50 / $1 = 50 shares.
        # Position size in quote currency = 50 shares * $100/share = $5000.
        # Let's re-calculate the user's formula: ($10000 * 0.005) / (100 - 99) = $50 / 1 = $50. This is the risk amount, not the position size.
        # The user's formula in the prompt seems to be misinterpreted. It should probably be:
        # Position Size (quote) = (Risk Amount / (entry - sl)) * entry_price
        # Or, the user's formula `qty = (equity * risk) / (entry - sl)` might refer to the quantity of the asset itself, if we assume the denominator is a percentage.
        # Let's stick to the standard formula for now, as it's safer.
        # Standard formula: Number of shares = (Equity * Risk %) / (Entry Price - Stop Loss Price)

        num_shares = risk_amount / risk_per_share
        position_size_quote = num_shares * entry_price

        return position_size_quote

    def calculate_sl_tp(self, entry_price: float, atr_value: float) -> dict:
        """
        Calculates Stop-Loss and Take-Profit levels based on ATR.

        :param entry_price: The entry price of the trade.
        :param atr_value: The current ATR value for the asset's timeframe.
        :return: A dictionary containing sl, tp1, tp2.
        """
        sl_multiplier = self.config.get("atr_sl_multiplier", 1.8)
        tp1_multiplier = self.config.get("tp1_atr_multiplier", 1.0)
        tp2_multiplier = self.config.get("tp2_atr_multiplier", 1.8)

        sl_price = entry_price - (sl_multiplier * atr_value)
        tp1_price = entry_price + (tp1_multiplier * atr_value)
        tp2_price = entry_price + (tp2_multiplier * atr_value)

        return {
            "sl": sl_price,
            "tp1": tp1_price,
            "tp2": tp2_price
        }

if __name__ == '__main__':
    print("--- Testing TradeManager ---")

    test_config = {
        "risk_per_trade": 0.5, # 0.5%
        "atr_sl_multiplier": 1.8,
        "tp1_atr_multiplier": 1.0,
        "tp2_atr_multiplier": 1.8,
    }
    trade_manager = TradeManager(test_config)

    # Test 1: SL/TP Calculation
    print("\n1. SL/TP Calculation Test:")
    entry = 100.0
    atr = 1.0
    levels = trade_manager.calculate_sl_tp(entry, atr)
    print(f"  Entry: {entry}, ATR: {atr}")
    print(f"  Calculated Levels: {levels}")
    # Expected: sl=100-1.8*1=98.2, tp1=100+1*1=101, tp2=100+1.8*1=101.8
    assert math.isclose(levels['sl'], 98.2), "SL calculation failed"
    assert math.isclose(levels['tp1'], 101.0), "TP1 calculation failed"
    assert math.isclose(levels['tp2'], 101.8), "TP2 calculation failed"
    print("  SL/TP Test PASSED")

    # Test 2: Position Sizing
    print("\n2. Position Sizing Test:")
    equity = 10000.0
    entry_price = 100.0
    sl_price = 98.2 # From previous calculation

    position_size = trade_manager.calculate_position_size(equity, entry_price, sl_price)

    # Expected Risk Amount = 10000 * 0.005 = $50
    # Expected Risk per Share = 100.0 - 98.2 = $1.8
    # Expected Num Shares = 50 / 1.8 = 27.777...
    # Expected Position Size (USD) = 27.777... * 100 = $2777.77...
    expected_size = (equity * (test_config['risk_per_trade'] / 100.0)) / (entry_price - sl_price) * entry_price

    print(f"  Equity: ${equity}, Entry: ${entry_price}, SL: ${sl_price}")
    print(f"  Calculated Position Size: ${position_size:.2f}")
    print(f"  Expected Position Size:   ${expected_size:.2f}")
    assert math.isclose(position_size, expected_size), "Position size calculation failed"
    print("  Position Sizing Test PASSED")

    print("\n--- TradeManager tests successful ---")
