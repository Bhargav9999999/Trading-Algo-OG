"""Fibonacci retracement & extension calculator for swing points."""
import pandas as pd
import numpy as np


def find_swing(df: pd.DataFrame, lookback: int = 50):
    """Return (swing_high, swing_low, high_idx, low_idx) over lookback window."""
    window = df.tail(lookback)
    high_idx = window["high"].idxmax()
    low_idx = window["low"].idxmin()
    return float(window.loc[high_idx, "high"]), float(window.loc[low_idx, "low"]), high_idx, low_idx


def fib_levels(high: float, low: float) -> dict:
    """Return dict of retracement levels."""
    diff = high - low
    return {
        "0.0": high,
        "0.236": high - 0.236 * diff,
        "0.382": high - 0.382 * diff,
        "0.500": high - 0.500 * diff,
        "0.618": high - 0.618 * diff,
        "0.786": high - 0.786 * diff,
        "1.0": low,
    }


def fib_extension(high: float, low: float, ratio: float = 1.618) -> float:
    """Return extension target above swing high (bullish)."""
    return high + (high - low) * (ratio - 1.0)