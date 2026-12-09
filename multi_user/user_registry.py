"""Encrypted user registry. Falls back to plaintext if no REGISTRY_KEY."""
import json
import os

_registry_path = "multi_user/user_registry.json"


def _cipher():
    key = os.getenv("REGISTRY_KEY", "").strip()
    if not key:
        return None
    try:
        from cryptography.fernet import Fernet
        return Fernet(key.encode())
    except Exception:
        return None


def _encrypt(value: str) -> str:
    c = _cipher()
    return c.encrypt(value.encode()).decode() if c else value


def _decrypt(value: str) -> str:
    c = _cipher()
    if not c:
        return value
    try:
        return c.decrypt(value.encode()).decode()
    except Exception:
        return value   # already plaintext or wrong key


def load_registry() -> dict:
    if not os.path.exists(_registry_path):
        return {}
    with open(_registry_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    for uid, entry in raw.items():
        if "password" in entry:
            entry["password"] = _decrypt(entry["password"])
    return raw


def save_registry(reg: dict) -> None:
    out = {}
    for uid, entry in reg.items():
        copy = dict(entry)
        if "password" in copy:
            copy["password"] = _encrypt(copy["password"])
        out[uid] = copy
    with open(_registry_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)