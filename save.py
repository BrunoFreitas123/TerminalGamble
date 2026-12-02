"""Save file, per-game statistics and the stats screen."""
import json
from pathlib import Path

from ui import RESET, RED, GREEN, YELLOW, DIM, ask, header

START_MONEY = 500
SAVE_PATH = Path.home() / ".terminal_casino.json"


GAME_NAMES = {"blackjack": "Blackjack", "poker": "Poker", "roulette": "Roulette", "slots": "Slots"}


def load_save():
    data = {"money": START_MONEY, "peak": START_MONEY, "stats": {}}
    try:
        loaded = json.loads(SAVE_PATH.read_text())
        if isinstance(loaded.get("money"), int) and loaded["money"] > 0:
            data["money"] = loaded["money"]
            data["peak"] = max(int(loaded.get("peak", data["money"])), data["money"])
            data["stats"] = loaded.get("stats", {}) if isinstance(loaded.get("stats"), dict) else {}
    except (OSError, ValueError, AttributeError):
        pass
    return data


def write_save(data):
    try:
        SAVE_PATH.write_text(json.dumps(data, indent=2))
    except OSError:
        pass


def record(data, game, delta, money):
    st = data["stats"].setdefault(game, {"sessions": 0, "net": 0, "best": 0, "worst": 0})
    st["sessions"] += 1
    st["net"] += delta
    st["best"] = max(st["best"], delta)
    st["worst"] = min(st["worst"], delta)
    data["peak"] = max(data["peak"], money)
    data["money"] = money
    write_save(data)


def fmt(n):
    return f"{GREEN}+${n}{RESET}" if n > 0 else f"{RED}-${abs(n)}{RESET}" if n < 0 else "$0"


def show_stats(data):
    header("STATS", data["money"])
    print(f"  Peak bankroll: {YELLOW}${data['peak']}{RESET}\n")
    print(f"  {'Game':<16}{'Sessions':<10}{'Net':<14}{'Best':<14}Worst")
    total = 0
    for key, name in GAME_NAMES.items():
        st = data["stats"].get(key)
        if not st:
            print(f"  {name:<16}{DIM}not played yet{RESET}")
            continue
        total += st["net"]
        pad = lambda n: fmt(n) + " " * (14 - len(f"{'+' if n > 0 else '-' if n < 0 else ''}${abs(n)}"))
        print(f"  {name:<16}{st['sessions']:<10}{pad(st['net'])}{pad(st['best'])}{fmt(st['worst'])}")
    print(f"\n  Overall: {fmt(total)}")
    print(f"{DIM}\n  Save file: {SAVE_PATH}{RESET}")
    ask("\nPress Enter to return...")
