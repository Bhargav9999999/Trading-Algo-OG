"""In-memory registry — replace with encrypted DB in production."""
import json

_registry_path = "multi_user/user_registry.json"


def load_registry() -> dict:
    with open(_registry_path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_registry(reg: dict):
    with open(_registry_path, "w", encoding="utf-8") as f:
        json.dump(reg, f, indent=2)