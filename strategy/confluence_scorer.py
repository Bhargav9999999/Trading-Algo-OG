"""Score a zone-based setup using Fibonacci confluence (0–100)."""


def score_setup(zone: dict, fib: dict, direction: str) -> int:
    score = 0
    proximal = zone["proximal"]

    # 1) Zone type matches direction (40 pts)
    if (direction == "BUY" and zone["type"] == "demand") or \
       (direction == "SELL" and zone["type"] == "supply"):
        score += 40

    # 2) Proximal aligns with 50–61.8% Fib zone (40 pts)
    fib_50 = fib["0.500"]
    fib_618 = fib["0.618"]
    lo, hi = min(fib_50, fib_618), max(fib_50, fib_618)
    if lo <= proximal <= hi:
        score += 40
    elif min(fib["0.382"], fib["0.500"]) <= proximal <= max(fib["0.382"], fib["0.500"]):
        score += 20  # partial confluence

    # 3) FVG presence (20 pts) — zone detector guarantees FVG
    score += 20
    return min(score, 100)