"""Kill switch if drawdown exceeds max allowed percentage."""
import MetaTrader5 as mt5


class DrawdownMonitor:
    def __init__(self, max_drawdown_pct: float = 2.0):    # ← 20 → 5 → 2
        self.max_dd = max_drawdown_pct / 100.0
        self.peak_equity = None

    def update(self):
        info = mt5.account_info()
        if self.peak_equity is None or info.equity > self.peak_equity:
            self.peak_equity = info.equity

    def breached(self) -> bool:
        self.update()
        info = mt5.account_info()
        if self.peak_equity is None or self.peak_equity == 0:
            return False
        dd = (self.peak_equity - info.equity) / self.peak_equity
        return dd >= self.max_dd

    def current_dd_pct(self) -> float:
        self.update()
        info = mt5.account_info()
        if not self.peak_equity:
            return 0.0
        return (self.peak_equity - info.equity) / self.peak_equity * 100