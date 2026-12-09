"""Position sizer tuned for 0.25% risk per trade (supports 2% drawdown)."""
import MetaTrader5 as mt5


def calculate_lot(symbol: str, equity: float, stop_distance: float,
                  risk_pct: float = 0.25,           # ← was 1.0
                  min_lot: float = 0.01, max_lot: float = 0.05) -> float:
    info = mt5.symbol_info(symbol)
    if info is None:
        raise ValueError(f"Symbol {symbol} not found")

    tick_value = info.trade_tick_value
    tick_size = info.trade_tick_size
    if tick_size == 0 or tick_value == 0:
        return min_lot

    risk_amount = equity * (risk_pct / 100.0)
    value_per_lot = tick_value / tick_size
    raw_lot = risk_amount / (stop_distance * value_per_lot)

    step = info.volume_step
    lot = max(min_lot, min(max_lot, round(raw_lot / step) * step))
    return round(lot, 2)