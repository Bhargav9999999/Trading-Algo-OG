"""Spawn one isolated Trader process per user account."""
import subprocess
import sys
import os


def launch_for_account(login: int, password: str, server: str, env_overrides: dict = None):
    env = os.environ.copy()
    env.update({
        "MT5_LOGIN": str(login),
        "MT5_PASSWORD": password,
        "MT5_SERVER": server,
    })
    if env_overrides:
        env.update(env_overrides)

    proc = subprocess.Popen(
        [sys.executable, "main.py"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    return proc