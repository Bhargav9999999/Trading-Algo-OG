"""Combine zone + Fibonacci with proximity, freshness, and mitigation gates."""
import pandas as pd
from .zone_detector import detect_zones
from .fibonacci_engine import find_swing, fib_levels
from .confluence_scorer import score_setup


def generate_signal(df: pd.DataFrame, symbol: str, min_score: int = 60,
                    max_distance_atr: float = 0.5,
                    max_zone_age_bars: int = 100):
    swing_high, swing_low, _, _ = find_swing(df, lookback=50)
    fib = fib_levels(swing_high, swing_low)
    zones = detect_zones(df)

    if len(df) < 20:
        return {"signal": "HOLD", "symbol": symbol}

    current_price = float(df.iloc[-1]["close"])
    atr_series = (df["high"] - df["low"]).rolling(14).mean()
    atr = float(atr_series.iloc[-1]) if not pd.isna(atr_series.iloc[-1]) else 0.0
    if atr <= 0:
        return {"signal": "HOLD", "symbol": symbol}

    last_idx = len(df) - 1
    best = None
    for zone in zones[-5:]:
        direction = "BUY" if zone["type"] == "demand" else "SELL"
        proximal = zone["proximal"]

        # Gate 1: Price must be near the zone
        distance_atr = abs(current_price - proximal) / atr
        if distance_atr > max_distance_atr:
            continue

        # Gate 2: Zone must be fresh
        age = last_idx - zone["created_idx"]
        if age > max_zone_age_bars:
            continue

        # Gate 3: Zone must not be already traded through (mitigated)
        zone_slice = df.iloc[zone["created_idx"] + 1:]
        if len(zone_slice) > 0:
            if direction == "BUY" and (zone_slice["low"] < zone["distal"]).any():
                continue
            if direction == "SELL" and (zone_slice["high"] > zone["distal"]).any():
                continue

        score = score_setup(zone, fib, direction)
        if score >= min_score and (best is None or score > best["score"]):
            best = {
                "signal": direction,
                "zone": zone,
                "fib": fib,
                "score": score,
                "symbol": symbol,
                "current_price": current_price,
                "distance_atr": distance_atr,
            }
    return best if best else {"signal": "HOLD", "symbol": symbol}