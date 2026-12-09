"""Minimal vectorised backtest for the SD+Fib strategy."""
import pandas as pd
from strategy.signal_generator import generate_signal


def backtest(df: pd.DataFrame, symbol: str = "EURUSD") -> dict:
    trades = []
    for i in range(100, len(df) - 10):
        window = df.iloc[:i].copy()
        signal = generate_signal(window, symbol)
        if signal["signal"] == "HOLD":
            continue
        entry = df.iloc[i]["close"]
        direction = signal["signal"]
        sl = signal["zone"]["distal"]
        risk = abs(entry - sl)
        tp = entry + 2 * risk if direction == "BUY" else entry - 2 * risk

        # Simple forward simulation
        for j in range(i + 1, min(i + 50, len(df))):
            high, low = df.iloc[j]["high"], df.iloc[j]["low"]
            if direction == "BUY":
                if low <= sl:
                    trades.append({"result": -risk, "outcome": "SL"})
                    break
                if high >= tp:
                    trades.append({"result": 2 * risk, "outcome": "TP"})
                    break
            else:
                if high >= sl:
                    trades.append({"result": -risk, "outcome": "SL"})
                    break
                if low <= tp:
                    trades.append({"result": 2 * risk, "outcome": "TP"})
                    break

    if not trades:
        return {"total_trades": 0}
    pnl = sum(t["result"] for t in trades)
    wins = sum(1 for t in trades if t["result"] > 0)
    return {
        "total_trades": len(trades),
        "win_rate": wins / len(trades) * 100,
        "total_pnl": pnl,
        "expectancy": pnl / len(trades),
    }