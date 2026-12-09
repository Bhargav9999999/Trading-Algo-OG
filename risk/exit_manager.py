"""Three-stage exit: partial profit at 1:1, breakeven SL, trailing stop."""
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

    def _manage_position(self, pos):
        info = mt5.symbol_info(pos.symbol)
        if info is None:
            return
        tick = mt5.symbol_info_tick(pos.symbol)
        if tick is None:
            return

        price = tick.bid if pos.type == mt5.POSITION_TYPE_BUY else tick.ask
        entry = pos.price_open
        sl = pos.sl
        tp = pos.tp

        if sl == 0.0:
            log.warning("Position #%s has no SL set — skipping exit mgmt", pos.ticket)
            return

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

        tp1_done = self._tp1_already_done(pos, entry)

        if profit_r >= self.tp1_rr and not tp1_done:
            self._partial_close(pos, self.partial_ratio)
            if self.move_be:
                self._set_sl(pos, entry)
                log.info("TP1 hit #%s | closed %.0f%% | SL→BE",
                         pos.ticket, self.partial_ratio * 100)

        elif self.trail and tp1_done and profit_r > self.tp1_rr:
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

    def _tp1_already_done(self, pos, entry) -> bool:
        if pos.type == mt5.POSITION_TYPE_BUY:
            return pos.sl >= entry * 0.9999
        return pos.sl <= entry * 1.0001

    def _partial_close(self, pos, ratio: float):
        info = mt5.symbol_info(pos.symbol)
        step = info.volume_step
        target = round((pos.volume * ratio) / step) * step

        # If remainder would drop below min volume, skip partial (avoid closing full)
        if pos.volume - target < info.volume_min:
            return

        close_vol = max(info.volume_min, min(pos.volume - info.volume_min, target))
        if close_vol < info.volume_min:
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
        new_sl = round(new_sl, info.digits)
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