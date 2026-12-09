"""Three-stage exit: partial profit at 1:1, breakeven SL, trailing stop.

Runs every cycle. Designed to pair with 0.25% risk / 2% drawdown.
All actions are idempotent — safe to call repeatedly.
"""
import MetaTrader5 as mt5
from utils.logger import get_logger

log = get_logger(__name__)


class ExitManager:
    def __init__(self, magic: int, partial_ratio: float = 0.5,
                 tp1_rr: float = 1.0, tp2_rr: float = 2.0,
                 move_be: bool = True, trail: bool = True,
                 trail_distance_r: float = 0.5):
        self.magic = magic
        self.partial_ratio = partial_ratio
        self.tp1_rr = tp1_rr
        self.tp2_rr = tp2_rr
        self.move_be = move_be
        self.trail = trail
        self.trail_distance_r = trail_distance_r

    # ── Public ──────────────────────────────────────────
    def manage_all(self):
        positions = mt5.positions_get()
        if positions is None:
            return
        for pos in positions:
            if pos.magic != self.magic:
                continue
            try:
                self._manage_position(pos)
            except Exception as e:
                log.error("Exit manager error on #%s: %s", pos.ticket, e)

    # ── Per-position logic ──────────────────────────────
    def _manage_position(self, pos):
        # Derive initial risk R from original SL vs entry price.
        # We store the original SL by reading the position's current SL
        # ONLY when it hasn't been touched yet. After we move SL to BE,
        # we recover R from TP distance / tp2_rr (since TP2 = 2R by design).
        info = mt5.symbol_info(pos.symbol)
        if info is None:
            return
        tick = mt5.symbol_info_tick(pos.symbol)
        if tick is None:
            return

        price = tick.bid if pos.type == mt5.POSITION_TYPE_BUY else tick.ask
        entry = pos.price_open
        sl    = pos.sl
        tp    = pos.tp

        # Recover original R: if SL still at original (below entry for BUY),
        # R = entry - SL. If SL is at BE or above, use TP2 distance / tp2_rr.
        if pos.type == mt5.POSITION_TYPE_BUY:
            if sl < entry:
                original_r = entry - sl
            elif tp > entry:
                original_r = (tp - entry) / self.tp2_rr
            else:
                return
            profit_r = (price - entry) / original_r if original_r > 0 else 0
        else:
            if sl > entry:
                original_r = sl - entry
            elif tp < entry:
                original_r = (entry - tp) / self.tp2_rr
            else:
                return
            profit_r = (entry - price) / original_r if original_r > 0 else 0

        # ── Stage 1: TP1 hit → partial close + move SL to BE ──
        if profit_r >= self.tp1_rr and not self._tp1_already_done(pos, entry):
            self._partial_close(pos, self.partial_ratio)
            if self.move_be:
                self._set_sl(pos, entry)
            log.info("TP1 hit #%s | closed %.0f%% | SL→BE",
                     pos.ticket, self.partial_ratio * 100)

        # ── Stage 2: Trailing after TP1 ─────────────
        elif self.trail and self._tp1_already_done(pos, entry) and profit_r > self.tp1_rr:
            if pos.type == mt5.POSITION_TYPE_BUY:
                new_sl = price - self.trail_distance_r * original_r
                if new_sl > sl and new_sl < price:
                    self._set_sl(pos, new_sl)
                    log.info("Trail #%s | SL→%.5f", pos.ticket, new_sl)
            else:
                new_sl = price + self.trail_distance_r * original_r
                if (sl == 0 or new_sl < sl) and new_sl > price:
                    self._set_sl(pos, new_sl)
                    log.info("Trail #%s | SL→%.5f", pos.ticket, new_sl)

    # ── Helpers ─────────────────────────────────────────
    def _tp1_already_done(self, pos, entry) -> bool:
        """TP1 is 'done' if SL has been moved to breakeven or beyond."""
        if pos.type == mt5.POSITION_TYPE_BUY:
            return pos.sl >= entry * 0.9999
        return pos.sl <= entry * 1.0001

    def _partial_close(self, pos, ratio: float):
        info = mt5.symbol_info(pos.symbol)
        step = info.volume_step
        close_vol = round((pos.volume * ratio) / step) * step
        close_vol = max(info.volume_min, min(pos.volume - info.volume_min, close_vol))
        if close_vol <= 0:
            return
        tick = mt5.symbol_info_tick(pos.symbol)
        price = tick.bid if pos.type == mt5.POSITION_TYPE_BUY else tick.ask
        req = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": pos.symbol,
            "position": pos.ticket,
            "volume": close_vol,
            "type": mt5.ORDER_TYPE_SELL if pos.type == mt5.POSITION_TYPE_BUY
                    else mt5.ORDER_TYPE_BUY,
            "price": price,
            "deviation": 20,
            "magic": self.magic,
            "comment": "TP1_partial",
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        res = mt5.order_send(req)
        if res.retcode != mt5.TRADE_RETCODE_DONE:
            log.error("Partial close failed #%s: %s", pos.ticket, res.retcode)

    def _set_sl(self, pos, new_sl: float):
        info = mt5.symbol_info(pos.symbol)
        digits = info.digits
        new_sl = round(new_sl, digits)
        req = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": pos.symbol,
            "position": pos.ticket,
            "sl": new_sl,
            "tp": pos.tp,
            "magic": self.magic,
        }
        res = mt5.order_send(req)
        if res.retcode != mt5.TRADE_RETCODE_DONE:
            log.error("SL modify failed #%s: %s", pos.ticket, res.retcode)