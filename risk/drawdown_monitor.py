"""Kill switch if drawdown exceeds max allowed % — persisted across restarts."""
import MetaTrader5 as mt5
from risk.state_persistence import load_state, save_state


class DrawdownMonitor:
    def __init__(self, max_drawdown_pct: float = 2.0):
        self.max_dd = max_drawdown_pct / 100.0
        state = load_state()
        self.peak_equity = state.get("peak_equity")

    def update(self):
        info = mt5.account_info()
        if info is None:
            return
        if self.peak_equity is None or info.equity > self.peak_equity:
            self.peak_equity = info.equity
            state = load_state()
            state["peak_equity"] = self.peak_equity
            save_state(state)

    def breached(self) -> bool:
        self.update()
        info = mt5.account_info()
        if info is None or not self.peak_equity:
            return False
        dd = (self.peak_equity - info.equity) / self.peak_equity
        return dd >= self.max_dd

    def current_dd_pct(self) -> float:
        self.update()
        info = mt5.account_info()
        if info is None or not self.peak_equity:
            return 0.0
        return (self.peak_equity - info.equity) / self.peak_equity * 100