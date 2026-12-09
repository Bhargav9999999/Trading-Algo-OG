"""Single-user entry point: connect → analyse → size → execute → guard."""
import os
import time
import datetime
import pandas as pd
import MetaTrader5 as mt5
from dotenv import load_dotenv

from execution.python_bridge.mt5_connector import connect, shutdown, get_rates, account_equity
from strategy.signal_generator import generate_signal
from risk.position_sizer import calculate_lot
from risk.daily_profit_guard import DailyProfitGuard
from risk.drawdown_monitor import DrawdownMonitor
from risk.trade_validator import validate_trade
from utils.logger import get_logger

load_dotenv()
log = get_logger(__name__)

SYMBOL = "EURUSD"
TIMEFRAME = mt5.TIMEFRAME_H1
LOOKBACK = int(os.getenv("LOOKBACK_BARS", 200))
DAILY_LIMIT = float(os.getenv("DAILY_PROFIT_LIMIT", 100))
RISK_PCT = float(os.getenv("RISK_PER_TRADE_PCT", 1.0))
MIN_LOT = float(os.getenv("MIN_LOT", 0.01))
MAX_LOT = float(os.getenv("MAX_LOT", 0.05))
MAX_DD = float(os.getenv("MAX_DRAWDOWN_PCT", 20))

profit_guard = DailyProfitGuard(DAILY_LIMIT)
dd_monitor = DrawdownMonitor(MAX_DD)


def build_rates_df(rates) -> pd.DataFrame:
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    df.rename(columns={"tick_volume": "volume"}, inplace=True)
    return df


def send_order(direction: str, symbol: str, lot: float, sl: float, tp: float):
    tick = mt5.symbol_info_tick(symbol)
    price = tick.ask if direction == "BUY" else tick.bid
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": lot,
        "type": mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": 20,
        "magic": 20261209,
        "comment": "SD_Fib_Algo",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    result = mt5.order_send(request)
    if result.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("Order failed: %s", result.retcode)
        return None
    log.info("Order placed: ticket=%s lot=%.2f", result.order, lot)
    return result.order


def run_cycle():
    if dd_monitor.breached():
        log.warning("Drawdown breached — trading halted.")
        return
    if not profit_guard.can_trade():
        log.info("Daily profit cap reached — waiting for reset.")
        return

    rates = get_rates(SYMBOL, TIMEFRAME, LOOKBACK)
    if rates is None or len(rates) < 50:
        return
    df = build_rates_df(rates)
    signal = generate_signal(df, SYMBOL)

    if signal["signal"] == "HOLD":
        return

    zone = signal["zone"]
    fib = signal["fib"]
    direction = signal["signal"]
    entry = zone["proximal"]

    if direction == "BUY":
        sl = zone["distal"]
        risk = entry - sl
        tp = entry + 2.0 * risk         # 1:2 R:R
    else:
        sl = zone["distal"]
        risk = sl - entry
        tp = entry - 2.0 * risk

    equity = account_equity()
    lot = calculate_lot(SYMBOL, equity, abs(risk), RISK_PCT, MIN_LOT, MAX_LOT)

    ok, msg = validate_trade(SYMBOL, lot, direction)
    if not ok:
        log.warning("Validation failed: %s", msg)
        return

    log.info("Signal %s | score=%d | lot=%.2f | SL=%.5f | TP=%.5f",
             direction, signal["score"], lot, sl, tp)
    send_order(direction, SYMBOL, lot, sl, tp)


def main():
    if not connect(
        login=int(os.getenv("MT5_LOGIN")),
        password=os.getenv("MT5_PASSWORD"),
        server=os.getenv("MT5_SERVER"),
        path=os.getenv("MT5_PATH"),
    ):
        return
    log.info("Connected to MT5.")
    try:
        while True:
            now = datetime.datetime.now()
            # Run only during liquid hours (example: 08:00–20:00 UTC)
            if 8 <= now.hour < 20 and now.weekday() < 5:
                run_cycle()
            time.sleep(60)
    finally:
        shutdown()


if __name__ == "__main__":
    main()