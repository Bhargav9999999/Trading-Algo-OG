"""Pre-trade sanity checks."""
import MetaTrader5 as mt5


def validate_trade(symbol: str, lot: float, direction: str) -> tuple[bool, str]:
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
    return True, "OK"