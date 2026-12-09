"""Combine zone + Fibonacci into a final BUY/SELL/HOLD signal."""
import pandas as pd
from .zone_detector import detect_zones
from .fibonacci_engine import find_swing, fib_levels
from .confluence_scorer import score_setup


def generate_signal(df: pd.DataFrame, symbol: str, min_score: int = 60):
    """Return dict: {'signal': 'BUY'|'SELL'|'HOLD', 'zone':..., 'fib':..., 'score':...}
    or None if no setup.
    """
    swing_high, swing_low, _, _ = find_swing(df, lookback=50)
    fib = fib_levels(swing_high, swing_low)
    zones = detect_zones(df)

    best = None
    for zone in zones[-5:]:  # only recent zones
        direction = "BUY" if zone["type"] == "demand" else "SELL"
        score = score_setup(zone, fib, direction)
        if score >= min_score and (best is None or score > best["score"]):
            best = {
                "signal": direction,
                "zone": zone,
                "fib": fib,
                "score": score,
                "symbol": symbol,
            }
    return best if best else {"signal": "HOLD", "symbol": symbol}