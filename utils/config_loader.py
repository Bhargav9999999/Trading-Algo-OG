import yaml
from dataclasses import dataclass, field


@dataclass
class StrategyConfig:
    lookback_bars: int = 200
    entry_low: float = 0.50
    entry_high: float = 0.618
    min_score: int = 60


def load_yaml(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_strategy_config(path: str = "config/strategy_config.yaml") -> StrategyConfig:
    raw = load_yaml(path)["strategy"]
    return StrategyConfig(
        lookback_bars=raw.get("lookback_bars", 200),
        entry_low=raw["fibonacci"]["entry_zone_low"],
        entry_high=raw["fibonacci"]["entry_zone_high"],
        min_score=raw["confluence"]["min_score"],
    )