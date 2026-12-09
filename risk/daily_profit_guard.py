"""Track and enforce a $100 daily profit cap; reset at broker day boundary."""
import datetime
import MetaTrader5 as mt5


class DailyProfitGuard:
    def __init__(self, profit_limit: float = 100.0):
        self.profit_limit = profit_limit
        self.start_balance = None
        self.current_day = None

    def _today(self):
        return datetime.date.today()

    def refresh(self):
        """Call at the start of every trading cycle."""
        today = self._today()
        if self.current_day != today:
            info = mt5.account_info()
            self.start_balance = info.balance
            self.current_day = today

    def daily_pnl(self) -> float:
        info = mt5.account_info()
        return info.equity - self.start_balance

    def can_trade(self) -> bool:
        self.refresh()
        return self.daily_pnl() < self.profit_limit

    def remaining_profit(self) -> float:
        return max(0.0, self.profit_limit - self.daily_pnl())