"""Restart crashed user processes."""
import time
from .account_manager import launch_for_account
from .user_registry import load_registry


def supervise():
    registry = load_registry()
    processes = {}
    for uid, creds in registry.items():
        processes[uid] = launch_for_account(
            creds["login"], creds["password"], creds["server"]
        )
    while True:
        for uid, proc in list(processes.items()):
            if proc.poll() is not None:
                creds = registry[uid]
                processes[uid] = launch_for_account(
                    creds["login"], creds["password"], creds["server"]
                )
        time.sleep(10)