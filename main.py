import os, time, argparse, datetime
import pandas as pd
import MetaTrader5 as mt5
from dotenv import load_dotenv

from execution.python_bridge.mt5_connector import connect, shutdown, get_rates, account_equity
from strategy.signal_generator import generate_signal
from risk.position_sizer import calculate_lot
from risk.daily_profit_guard import DailyProfitGuard
from risk.drawdown_monitor import DrawdownMonitor
from risk.trade_validator import validate_trade
from risk.exit_manager import ExitManager              # ← NEW
from utils.market_selector import resolve_symbol, resolve_timeframe, ensure_symbol_ready
from utils.logger import get_logger

load_dotenv()
log = get_logger(__name__)

parser = argparse.ArgumentParser()
parser.add_argument("--symbol", type=str, default=None)
parser.add_argument("--timeframe", type=str, default=None)
args, _ = parser.parse_known_args()

SYMBOL = resolve_symbol(cli_symbol=args.symbol, config_symbol="XAUUSD")
TIMEFRAME, TF_NAME = resolve_timeframe(cli_tf=args.timeframe, config_tf="H1")

LOOKBACK       = int(os.getenv("LOOKBACK_BARS", 200))
DAILY_LIMIT    = float(os.getenv("DAILY_PROFIT_LIMIT", 100))
RISK_PCT       = float(os.getenv("RISK_PER_TRADE_PCT", 0.25))    # ← 1.0 → 0.25
MIN_LOT        = float(os.getenv("MIN_LOT", 0.01))
MAX_LOT        = float(os.getenv("MAX_LOT", 0.05))
MAX_DD         = float(os.getenv("MAX_DRAWDOWN_PCT", 2.0))       # ← 5 → 2
MIN_SCORE      = int(os.getenv("MIN_CONFLUENCE_SCORE", 70))      # ← 60 → 70

MAGIC = 20261209
profit_guard = DailyProfitGuard(DAILY_LIMIT)
dd_monitor   = DrawdownMonitor(MAX_DD)
exit_mgr = ExitManager(
    magic=MAGIC,
    partial_ratio=float(os.getenv("PARTIAL_EXIT_RATIO", 0.5)),
    tp1_rr=float(os.getenv("TP1_RR", 1.0)),
    tp2_rr=float(os.getenv("TP2_RR", 2.0)),
    move_be=os.getenv("MOVE_SL_TO_BREAKEVEN", "true").lower() == "true",
    trail=os.getenv("TRAIL_AFTER_TP1", "true").lower() == "true",
    trail_distance_r=float(os.getenv("TRAIL_DISTANCE_R", 0.5)),
)


def send_order(direction, symbol, lot, sl, tp):
    tick = mt5.symbol_info_tick(symbol)
    price = tick.ask if direction == "BUY" else tick.bid
    req = {
        "action": mt5.TRADE_ACTION_DEAL, "symbol": symbol, "volume": lot,
        "type": mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL,
        "price": price, "sl": sl, "tp": tp, "deviation": 20,
        "magic": MAGIC, "comment": "SD_Fib_Algo",
        "type_time": mt5.ORDER_TIME_GTC, "type_filling": mt5.ORDER_FILLING_IOC,
    }
    res = mt5.order_send(req)
    if res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("Order failed: %s", res.retcode); return None
    log.info("Order placed: ticket=%s lot=%.2f", res.order, lot)
    return res.order


def _has_open_position() -> bool:
    """With max_open_trades = 1, skip new signals if one is open."""
    positions = mt5.positions_get()
    return bool(positions) and any(p.magic == MAGIC for p in positions)


def run_cycle():
    # 1) Always manage exits first — even when guards block new trades
    exit_mgr.manage_all()

    if dd_monitor.breached():
        log.warning("Drawdown %.2f%% > 2%% — halted.", dd_monitor.current_dd_pct())
        return
    if not profit_guard.can_trade():
        log.info("Daily profit cap reached — waiting for reset."); return
    if _has_open_position():
        return

    rates = get_rates(SYMBOL, TIMEFRAME, LOOKBACK)
    if rates is None or len(rates) < 50: return
    df = pd.DataFrame(rates); df["time"] = pd.to_datetime(df["time"], unit="s")
    df.rename(columns={"tick_volume": "volume"}, inplace=True)

    signal = generate_signal(df, SYMBOL, min_score=MIN_SCORE)
    if signal["signal"] == "HOLD": return

    zone = signal["zone"]; direction = signal["signal"]
    entry = zone["proximal"]; sl = zone["distal"]
    risk = (entry - sl) if direction == "BUY" else (sl - entry)
    tp = entry + 2 * risk if direction == "BUY" else entry - 2 * risk

    lot = calculate_lot(SYMBOL, account_equity(), abs(risk), RISK_PCT, MIN_LOT, MAX_LOT)
    ok, msg = validate_trade(SYMBOL, lot, direction)
    if not ok: log.warning("Validation failed: %s", msg); return

    log.info("Signal %s | score=%d | lot=%.2f | SL=%.5f | TP=%.5f",
             direction, signal["score"], lot, sl, tp)
    send_order(direction, SYMBOL, lot, sl, tp)


def main():
    if not connect(int(os.getenv("MT5_LOGIN")), os.getenv("MT5_PASSWORD"),
                   os.getenv("MT5_SERVER"), os.getenv("MT5_PATH")):
        return
    if not ensure_symbol_ready(SYMBOL):
        log.error("Symbol not tradable."); shutdown(); return

    log.info("Connected | %s | %s | risk=%.2f%%/trade | DD_cap=2%% | daily=$%.0f | min_score=%d",
             SYMBOL, TF_NAME, RISK_PCT, DAILY_LIMIT, MIN_SCORE)
    try:
        while True:
            now = datetime.datetime.now()
            if 8 <= now.hour < 20 and now.weekday() < 5:
                run_cycle()
            time.sleep(30)          # ← 60s → 30s (faster exit management)
    finally:
        shutdown()


if __name__ == "__main__":
    main()