# SD-Fib Confluence Trading Algo

Supply/Demand + Fibonacci confluence strategy for MT5, with strict
risk management (0.01–0.05 lot clamp, $100/day profit cap, 1:2 R:R).

## Quick Start

1. `pip install -r requirements.txt`
2. Copy `.env.example` → `.env` and fill in MT5 credentials.
3. Open MT5 terminal and log in.
4. `python main.py`

## Architecture

- **Strategy** (`strategy/`): zone detection + Fibonacci scoring.
- **Risk** (`risk/`): position sizing, daily profit guard, drawdown kill switch.
- **Execution** (`execution/`): Python bridge (default) or C++ named-pipe bridge.
- **EA** (`execution/mql5_ea/`): compile `TradingAlgoEA.mq5` in MetaEditor
  and attach to a chart if using the pipe bridge.

## Backtest

```bash
python -c "from backtest.run_backtest import backtest; import pandas as pd; ..."
```

## ⚠️ Disclaimer

Trading involves substantial risk. Backtest thoroughly, paper-trade first,
and never risk capital you cannot afford to lose.