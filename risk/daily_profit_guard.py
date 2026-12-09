"""Daily profit cap that survives restarts and uses broker day boundary."""
import time
import MetaTrader5 as mt5
from risk.state_persistence import load_state, save_state


def _broker_day_id(symbol: str = "EURUSD") -> int:
    """Stable broker-day number derived from tick epoch. Changes once per day."""
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return int(time.time() // 86400)
    return int(tick.time // 86400)


class DailyProfitGuard:
    def __init__(self, profit_limit: float = 100.0, symbol: str = "EURUSD"):
        self.profit_limit = profit_limit
        self.symbol = symbol
        state = load_state()
        self.current_day = state.get("guard_day")
        self.start_balance = state.get("guard_start_balance")

    def refresh(self):
        today = _broker_day_id(self.symbol)
        if self.current_day != today:
            info = mt5.account_info()
            if info is None:
                return
            self.start_balance = info.balance
            self.current_day = today
            state = load_state()
            state["guard_day"] = today
            state["guard_start_balance"] = self.start_balance
            save_state(state)

    def daily_pnl(self) -> float:
        info = mt5.account_info()
        if info is None or self.start_balance is None:
            return 0.0
        return info.equity - self.start_balance

    def can_trade(self) -> bool:
        self.refresh()
        return self.daily_pnl() < self.profit_limit

    def remaining_profit(self) -> float:
        return max(0.0, self.profit_limit - self.daily_pnl())