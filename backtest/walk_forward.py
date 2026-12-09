"""Rolling walk-forward validation."""
import pandas as pd
from backtest.run_backtest import backtest


def walk_forward(df: pd.DataFrame, train_bars: int = 500, test_bars: int = 200):
    results = []
    start = 0
    while start + train_bars + test_bars <= len(df):
        test_slice = df.iloc[start + train_bars: start + train_bars + test_bars]
        stats = backtest(test_slice)
        results.append({"window_start": start, **stats})
        start += test_bars
    return pd.DataFrame(results)