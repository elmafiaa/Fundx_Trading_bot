from datetime import datetime, timedelta

class RiskManager:
    """
    Handles all operational risk guards for the trading bot.
    """
    def __init__(self, config: dict):
        """
        Initializes the RiskManager with the bot's configuration.

        :param config: A dictionary containing risk parameters, e.g.,
                       {
                           "max_positions": 3,
                           "max_daily_loss_percent": 1.5,
                           "risk_per_trade": 0.5,
                           "blacklist_duration_hours": 24,
                           "cooldown_duration_hours": 2
                       }
        """
        self.config = config
        self.daily_loss_pnl = 0.0
        self.consecutive_losses = 0
        self.blacklist = {}  # {symbol: expiry_datetime}
        self.cooldown_until = None

    def can_open_new_trade(self, symbol: str, open_positions: int, df_adx: float, df_chop: float) -> bool:
        """
        Checks all pre-trade risk guards to determine if a new trade can be opened.
        """
        # 1. Max Positions Guard
        if open_positions >= self.config.get("max_positions", 3):
            print("Risk Guard: Max positions reached.")
            return False

        # 2. Daily Loss Guard
        max_daily_loss = self.config.get("max_daily_loss_percent", 1.5)
        if self.daily_loss_pnl <= -max_daily_loss:
            print(f"Risk Guard: Max daily loss of {max_daily_loss}% reached.")
            return False

        # 3. Market State Guard
        if df_adx < 12 or df_chop > 70: # Example thresholds
            print(f"Risk Guard: Market state is unfavorable (ADX: {df_adx}, CHOP: {df_chop}).")
            return False

        # 4. Blacklist Guard
        if self.is_blacklisted(symbol):
            return False

        # 5. Cooldown Guard
        if self.is_in_cooldown():
            return False

        return True

    def is_blacklisted(self, symbol: str) -> bool:
        """Checks if a symbol is currently on the temporary blacklist."""
        if symbol in self.blacklist:
            if datetime.now() < self.blacklist[symbol]:
                print(f"Risk Guard: {symbol} is on the temporary blacklist.")
                return True
            else:
                # Remove expired blacklist entry
                del self.blacklist[symbol]
        return False

    def is_in_cooldown(self) -> bool:
        """Checks if the bot is in a cooldown period after consecutive losses."""
        if self.cooldown_until:
            if datetime.now() < self.cooldown_until:
                print(f"Risk Guard: Bot is in cooldown until {self.cooldown_until}.")
                return True
            else:
                self.cooldown_until = None
        return False

    def add_to_blacklist(self, symbol: str):
        """Adds a symbol to the blacklist for a configured duration."""
        duration = self.config.get("blacklist_duration_hours", 24)
        expiry = datetime.now() + timedelta(hours=duration)
        self.blacklist[symbol] = expiry
        print(f"Risk: {symbol} added to blacklist until {expiry}.")

    def start_cooldown(self):
        """Starts the cooldown period."""
        duration = self.config.get("cooldown_duration_hours", 2)
        self.cooldown_until = datetime.now() + timedelta(hours=duration)
        print(f"Risk: Cooldown started. Pausing for {duration} hours.")

    def update_trade_result(self, pnl: float, symbol: str):
        """
        Updates risk metrics after a trade is closed.
        :param pnl: The profit or loss from the trade (in percentage of total equity).
        :param symbol: The symbol of the trade that closed.
        """
        self.daily_loss_pnl += pnl

        if pnl < 0:
            self.consecutive_losses += 1
            if self.consecutive_losses >= 2:
                self.start_cooldown()

            # Check if this loss triggers blacklisting
            # (Logic for tracking per-symbol losses would be needed here)
        else:
            # Reset consecutive losses on a winning trade
            self.consecutive_losses = 0

if __name__ == '__main__':
    print("--- Testing RiskManager ---")

    test_config = {
        "max_positions": 2,
        "max_daily_loss_percent": 1.0,
        "cooldown_duration_hours": 0.001 # Short duration for testing
    }
    risk_manager = RiskManager(test_config)

    # Test 1: Can open trade initially?
    print("\n1. Initial check:")
    can_trade = risk_manager.can_open_new_trade('BTC/USDT', 0, 25, 50)
    print(f"Can open trade? {'Yes' if can_trade else 'No'}")
    assert can_trade

    # Test 2: Max positions guard
    print("\n2. Max positions check:")
    can_trade = risk_manager.can_open_new_trade('ETH/USDT', 2, 25, 50)
    print(f"Can open trade? {'Yes' if can_trade else 'No'}")
    assert not can_trade

    # Test 3: Daily loss guard
    print("\n3. Daily loss check:")
    risk_manager.update_trade_result(-0.6, 'BTC/USDT')
    risk_manager.update_trade_result(-0.5, 'ETH/USDT') # Total loss = 1.1%
    can_trade = risk_manager.can_open_new_trade('LTC/USDT', 0, 25, 50)
    print(f"Can open trade? {'Yes' if can_trade else 'No'}")
    assert not can_trade

    # Test 4: Cooldown guard (after 2 losses)
    print("\n4. Cooldown check:")
    # Reset daily loss to allow this check
    risk_manager.daily_loss_pnl = 0.0
    risk_manager.consecutive_losses = 0
    risk_manager.update_trade_result(-0.1, 'XRP/USDT')
    risk_manager.update_trade_result(-0.1, 'ADA/USDT') # 2nd consecutive loss
    can_trade = risk_manager.can_open_new_trade('SOL/USDT', 0, 25, 50)
    print(f"Can open trade? {'Yes' if can_trade else 'No'}")
    assert not can_trade

    print("\n--- RiskManager tests appear successful ---")
