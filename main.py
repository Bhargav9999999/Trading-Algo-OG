"""Single-user orchestrator with persistence, cooldown, and threaded exits."""
import os
import time
import argparse
import datetime
import threading
import pandas as pd
import MetaTrader5 as mt5
from dotenv import load_dotenv

from execution.python_bridge.mt5_connector import connect, shutdown, get_rates, account_equity
from strategy.signal_generator import generate_signal
from risk.position_sizer import calculate_lot
from risk.daily_profit_guard import DailyProfitGuard
from risk.drawdown_monitor import DrawdownMonitor
from risk.trade_validator import validate_trade
from risk.exit_manager import ExitManager
from risk.state_persistence import load_state, save_state
from utils.market_selector import resolve_symbol, resolve_timeframe, ensure_symbol_ready
from utils.logger import get_logger

load_dotenv()
log = get_logger(__name__)

parser = argparse.ArgumentParser(description="SD-Fib Confluence Trading Algo")
parser.add_argument("--symbol", type=str, default=None)
parser.add_argument("--timeframe", type=str, default=None)
args, _ = parser.parse_known_args()

SYMBOL = resolve_symbol(cli_symbol=args.symbol, config_symbol="XAUUSD")
TIMEFRAME, TF_NAME = resolve_timeframe(cli_tf=args.timeframe, config_tf="H1")

LOOKBACK         = int(os.getenv("LOOKBACK_BARS", 200))
DAILY_LIMIT      = float(os.getenv("DAILY_PROFIT_LIMIT", 100))
RISK_PCT         = float(os.getenv("RISK_PER_TRADE_PCT", 0.25))
MIN_LOT          = float(os.getenv("MIN_LOT", 0.01))
MAX_LOT          = float(os.getenv("MAX_LOT", 0.05))
MAX_DD           = float(os.getenv("MAX_DRAWDOWN_PCT", 2.0))
MIN_SCORE        = int(os.getenv("MIN_CONFLUENCE_SCORE", 70))
MAX_DAILY_TRADES = int(os.getenv("MAX_DAILY_TRADES", 3))
COOLDOWN_SEC     = int(os.getenv("COOLDOWN_AFTER_LOSS_SEC", 3600))
MAX_SPREAD_PTS   = int(os.getenv("MAX_SPREAD_POINTS", 30))
MAX_ZONE_DIST    = float(os.getenv("MAX_ZONE_DISTANCE_ATR", 0.5))
MAX_ZONE_AGE     = int(os.getenv("MAX_ZONE_AGE_BARS", 100))
EXIT_INTERVAL    = float(os.getenv("EXIT_LOOP_INTERVAL_SEC", 1.0))

MAGIC = 20261209
profit_guard = DailyProfitGuard(DAILY_LIMIT, symbol=SYMBOL)
dd_monitor = DrawdownMonitor(MAX_DD)
exit_mgr = ExitManager(
    magic=MAGIC,
    partial_ratio=float(os.getenv("PARTIAL_EXIT_RATIO", 0.5)),
    tp1_rr=float(os.getenv("TP1_RR", 1.0)),
    tp2_rr=float(os.getenv("TP2_RR", 2.0)),
    move_be=os.getenv("MOVE_SL_TO_BREAKEVEN", "true").lower() == "true",
    trail=os.getenv("TRAIL_AFTER_TP1", "true").lower() == "true",
    trail_distance_r=float(os.getenv("TRAIL_DISTANCE_R", 0.5)),
)


# ── Broker day helper ───────────────────────────────────
def _broker_day_id() -> int:
    tick = mt5.symbol_info_tick(SYMBOL)
    if tick is None:
        return int(time.time() // 86400)
    return int(tick.time // 86400)


# ── Trade counter (persisted) ───────────────────────────
def _trades_today() -> int:
    state = load_state()
    if state.get("trades_day") != _broker_day_id():
        return 0
    return int(state.get("trades_count", 0))


def _increment_trades() -> None:
    state = load_state()
    day_id = _broker_day_id()
    if state.get("trades_day") != day_id:
        state["trades_day"] = day_id
        state["trades_count"] = 0
    state["trades_count"] = state.get("trades_count", 0) + 1
    save_state(state)


# ── Cooldown after loss ─────────────────────────────────
def _recent_loss() -> bool:
    from_dt = datetime.datetime.now() - datetime.timedelta(seconds=COOLDOWN_SEC + 120)
    to_dt = datetime.datetime.now() + datetime.timedelta(minutes=1)
    deals = mt5.history_deals_get(from_dt, to_dt)
    if deals is None:
        return False
    cutoff = time.time() - COOLDOWN_SEC
    for d in deals:
        if (d.magic == MAGIC
                and d.entry == mt5.DEAL_ENTRY_OUT
                and d.profit < 0
                and d.time >= cutoff):
            return True
    return False


# ── Order placement with SL/TP validation ──────────────
def send_order(direction, symbol, lot, sl, tp, _retry=False):
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        log.error("No tick for %s", symbol)
        return None
    info = mt5.symbol_info(symbol)
    price = tick.ask if direction == "BUY" else tick.bid

    min_stop_price = (info.trade_stops_level or 0) * info.point
    if min_stop_price > 0:
        if direction == "BUY" and ((price - sl) < min_stop_price or (tp - price) < min_stop_price):
            log.error("BUY SL/TP too close to price (min %.5f)", min_stop_price)
            return None
        if direction == "SELL" and ((sl - price) < min_stop_price or (price - tp) < min_stop_price):
            log.error("SELL SL/TP too close to price (min %.5f)", min_stop_price)
            return None

    req = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": lot,
        "type": mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": 20,
        "magic": MAGIC,
        "comment": "SD_Fib_Algo",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    res = mt5.order_send(req)

    if res.retcode == mt5.TRADE_RETCODE_REQUOTE and not _retry:
        log.warning("Requote — retrying once")
        return send_order(direction, symbol, lot, sl, tp, _retry=True)

    if res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("Order failed retcode=%s comment=%s", res.retcode, res.comment)
        return None

    log.info("Order placed: ticket=%s lot=%.2f price=%.5f sl=%.5f tp=%.5f",
             res.order, lot, price, sl, tp)
    _increment_trades()
    return res.order


# ── Position helpers ────────────────────────────────────
def _has_open_position() -> bool:
    positions = mt5.positions_get()
    if not positions:
        return False
    return any(p.magic == MAGIC for p in positions)


# ── Exit manager thread ─────────────────────────────────
def _exit_loop():
    while True:
        try:
            exit_mgr.manage_all()
        except Exception as e:
            log.error("Exit loop error: %s", e)
        time.sleep(EXIT_INTERVAL)


# ── Main trading cycle ──────────────────────────────────
def run_cycle():
    if dd_monitor.breached():
        log.warning("Drawdown %.2f%% > %.1f%% — HALTED",
                    dd_monitor.current_dd_pct(), MAX_DD)
        return
    if not profit_guard.can_trade():
        log.info("Daily profit cap reached ($%.2f / $%.2f) — waiting for reset",
                 profit_guard.daily_pnl(), DAILY_LIMIT)
        return
    if _trades_today() >= MAX_DAILY_TRADES:
        log.info("Max trades today reached (%d/%d)", _trades_today(), MAX_DAILY_TRADES)
        return
    if _recent_loss():
        log.info("Cooldown active — recent loss within %ds", COOLDOWN_SEC)
        return
    if _has_open_position():
        return

    rates = get_rates(SYMBOL, TIMEFRAME, LOOKBACK)
    if rates is None or len(rates) < 50:
        return
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    df.rename(columns={"tick_volume": "volume"}, inplace=True)

    signal = generate_signal(df, SYMBOL, min_score=MIN_SCORE,
                             max_distance_atr=MAX_ZONE_DIST,
                             max_zone_age_bars=MAX_ZONE_AGE)
    if signal["signal"] == "HOLD":
        return

    zone = signal["zone"]
    direction = signal["signal"]
    entry = zone["proximal"]
    sl = zone["distal"]
    risk = (entry - sl) if direction == "BUY" else (sl - entry)
    if risk <= 0:
        return
    tp = entry + 2 * risk if direction == "BUY" else entry - 2 * risk

    lot = calculate_lot(SYMBOL, account_equity(), abs(risk),
                        RISK_PCT, MIN_LOT, MAX_LOT)
    ok, msg = validate_trade(SYMBOL, lot, direction, MAX_SPREAD_PTS)
    if not ok:
        log.warning("Validation failed: %s", msg)
        return

    log.info("Signal %s | score=%d | dist=%.2fATR | lot=%.2f | SL=%.5f | TP=%.5f",
             direction, signal["score"], signal["distance_atr"], lot, sl, tp)
    send_order(direction, SYMBOL, lot, sl, tp)


def main():
    if not connect(int(os.getenv("MT5_LOGIN")), os.getenv("MT5_PASSWORD"),
                   os.getenv("MT5_SERVER"), os.getenv("MT5_PATH")):
        return
    if not ensure_symbol_ready(SYMBOL):
        log.error("Symbol %s not tradable — exiting", SYMBOL)
        shutdown()
        return

    log.info("Connected | %s | %s | risk=%.2f%% | DD=%.1f%% | daily=$%.0f | "
             "max_trades=%d | min_score=%d | cooldown=%ds",
             SYMBOL, TF_NAME, RISK_PCT, MAX_DD, DAILY_LIMIT,
             MAX_DAILY_TRADES, MIN_SCORE, COOLDOWN_SEC)

    threading.Thread(target=_exit_loop, daemon=True, name="exit-loop").start()
    log.info("Exit manager thread started (interval=%.1fs)", EXIT_INTERVAL)

    try:
        while True:
            now = datetime.datetime.now()
            if now.weekday() < 5:
                try:
                    run_cycle()
                except Exception as e:
                    log.error("Cycle error: %s", e)
            time.sleep(30)
    finally:
        shutdown()


if __name__ == "__main__":
    main()