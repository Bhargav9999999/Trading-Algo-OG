"""Spawn one isolated process per user, log to files (no pipe blocking)."""
import subprocess
import sys
import os


def launch_for_account(login: int, password: str, server: str,
                       env_overrides: dict = None, log_dir: str = "logs"):
    os.makedirs(log_dir, exist_ok=True)
    log_file = open(f"{log_dir}/user_{login}.log", "a", encoding="utf-8")

    env = os.environ.copy()
    env.update({"MT5_LOGIN": str(login),
                "MT5_PASSWORD": password,
                "MT5_SERVER": server})
    if env_overrides:
        env.update(env_overrides)

    return subprocess.Popen(
        [sys.executable, "main.py"],
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )