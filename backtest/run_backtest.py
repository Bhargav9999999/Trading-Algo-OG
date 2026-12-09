"""Bar-by-bar backtest matching live exit behavior (partial + BE + trail)."""
import pandas as pd
from strategy.signal_generator import generate_signal


def _max_drawdown_r(results):
    peak, dd = 0.0, 0.0
    cum = 0.0
    for r in results:
        cum += r
        peak = max(peak, cum)
        dd = min(dd, cum - peak)
    return dd


def backtest(df: pd.DataFrame, symbol: str = "XAUUSD",
             min_score: int = 70, cost_r: float = 0.05,
             max_bars_in_trade: int = 100) -> dict:
    """Cost per trade in R terms. cost_r=0.05 → 5% of R lost to
    spread+commission. Increase to 0.10 if broker is expensive."""
    trades = []

    for i in range(100, len(df) - max_bars_in_trade):
        window = df.iloc[:i + 1]
        signal = generate_signal(window, symbol, min_score=min_score,
                                 max_distance_atr=0.5, max_zone_age_bars=100)
        if signal["signal"] == "HOLD":
            continue

        fill = float(df.iloc[i]["close"])
        direction = signal["signal"]
        sl = signal["zone"]["distal"]
        risk = abs(fill - sl)
        if risk <= 0:
            continue
        tp1 = fill + risk if direction == "BUY" else fill - risk
        tp2 = fill + 2 * risk if direction == "BUY" else fill - 2 * risk

        tp1_hit = False
        pnl_r = 0.0
        be_sl = fill

        for j in range(i + 1, min(i + 1 + max_bars_in_trade, len(df))):
            high = float(df.iloc[j]["high"])
            low = float(df.iloc[j]["low"])

            if direction == "BUY":
                # Full stop first (worst case if SL & TP1 same bar)
                if not tp1_hit and low <= sl:
                    pnl_r = -1.0
                    break
                if not tp1_hit and high >= tp1:
                    tp1_hit = True
                    be_sl = fill
                if tp1_hit and low <= be_sl:
                    pnl_r = 0.5
                    break
                if high >= tp2:
                    pnl_r = 1.5 if tp1_hit else 2.0
                    break
            else:
                if not tp1_hit and high >= sl:
                    pnl_r = -1.0
                    break
                if not tp1_hit and low <= tp1:
                    tp1_hit = True
                    be_sl = fill
                if tp1_hit and high >= be_sl:
                    pnl_r = 0.5
                    break
                if low <= tp2:
                    pnl_r = 1.5 if tp1_hit else 2.0
                    break

        trades.append({"result_R": pnl_r - cost_r})

    if not trades:
        return {"total_trades": 0, "expectancy_R": 0.0,
                "win_rate": 0.0, "max_dd_R": 0.0, "total_R": 0.0}

    results = [t["result_R"] for t in trades]
    wins = sum(1 for r in results if r > 0)
    return {
        "total_trades": len(trades),
        "win_rate": wins / len(trades) * 100,
        "expectancy_R": sum(results) / len(results),
        "total_R": sum(results),
        "max_dd_R": _max_drawdown_r(results),
    }