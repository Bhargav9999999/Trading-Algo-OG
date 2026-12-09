"""Pre-trade checks including spread filter (critical on XAUUSD)."""
import MetaTrader5 as mt5


def validate_trade(symbol: str, lot: float, direction: str,
                   max_spread_points: int = 30) -> tuple[bool, str]:
    info = mt5.symbol_info(symbol)
    if info is None:
        return False, f"Symbol {symbol} unavailable"
    if not info.visible:
        return False, f"Symbol {symbol} not visible in Market Watch"
    if lot < info.volume_min:
        return False, f"Lot {lot} below min {info.volume_min}"
    if lot > info.volume_max:
        return False, f"Lot {lot} above max {info.volume_max}"
    if direction not in ("BUY", "SELL"):
        return False, f"Invalid direction {direction}"

    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return False, "No tick data — market closed or symbol unavailable"

    if info.point > 0:
        spread_points = (tick.ask - tick.bid) / info.point
        if spread_points > max_spread_points:
            return False, f"Spread {spread_points:.0f} pts > max {max_spread_points}"

    return True, "OK"