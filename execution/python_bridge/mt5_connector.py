"""Thin wrapper around the official MetaTrader5 package."""
import MetaTrader5 as mt5


def connect(login: int, password: str, server: str, path: str = None) -> bool:
    kwargs = {"login": login, "password": password, "server": server}
    if path:
        kwargs["path"] = path
    if not mt5.initialize(**kwargs):
        print(f"MT5 init failed: {mt5.last_error()}")
        return False
    return True


def shutdown():
    mt5.shutdown()


def get_rates(symbol: str, timeframe, count: int):
    return mt5.copy_rates_from_pos(symbol, timeframe, 0, count)


def account_equity() -> float:
    return mt5.account_info().equity