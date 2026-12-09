"""Supply/Demand zone detection with Fair Value Gap (FVG) confirmation."""
import pandas as pd
import numpy as np


def detect_fvg(df: pd.DataFrame) -> pd.Series:
    """Return boolean mask where a Fair Value Gap exists on candle i."""
    fvg = pd.Series(False, index=df.index)
    # Bullish FVG: low[i] > high[i-2]
    fvg |= (df["low"] > df["high"].shift(2))
    # Bearish FVG: high[i] < low[i-2]
    fvg |= (df["high"] < df["low"].shift(2))
    return fvg


def detect_zones(df: pd.DataFrame, base_max: int = 3,
                 impulse_mult: float = 1.5, fvg_required: bool = True):
    """Return list of demand/supply zones as dicts.
    Each zone: {'type': 'demand'|'supply', 'proximal': float, 'distal': float,
                'created_idx': int}
    """
    df = df.copy().reset_index(drop=True)
    df["atr"] = (df["high"] - df["low"]).rolling(14).mean()
    fvg_mask = detect_fvg(df)

    zones = []
    i = 3
    while i < len(df) - 1:
        # Check for an impulsive move starting at i
        move = abs(df.loc[i, "close"] - df.loc[i - 1, "close"])
        if df.loc[i, "atr"] > 0 and move > impulse_mult * df.loc[i, "atr"]:
            # Base = candles before the impulse
            base_start = max(0, i - base_max)
            base = df.iloc[base_start:i]
            if len(base) == 0:
                i += 1
                continue
            if df.loc[i, "close"] > df.loc[i - 1, "close"]:
                # Bullish impulse → demand zone
                z_type = "demand"
                proximal = base["high"].max()
                distal = base["low"].min()
            else:
                z_type = "supply"
                proximal = base["low"].min()
                distal = base["high"].max()

            if fvg_required and not fvg_mask.iloc[i]:
                i += 1
                continue

            zones.append({
                "type": z_type,
                "proximal": float(proximal),
                "distal": float(distal),
                "created_idx": int(i),
            })
        i += 1
    return zones