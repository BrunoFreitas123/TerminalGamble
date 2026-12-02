"""Roulette: single-zero wheel with number, dozen, column and even-money bets."""
import random
import time

from ui import RESET, RED, GREEN, YELLOW, DIM, ask, header

RED_NUMS = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
BET_KEYS = {"red", "black", "even", "odd", "low", "high", "d1", "d2", "d3", "c1", "c2", "c3"}


def color_of(n):
    return "green" if n == 0 else "red" if n in RED_NUMS else "black"


def chip(n):
    bg = {"red": "\033[41;97m", "black": "\033[100;97m", "green": "\033[42;30m"}[color_of(n)]
    return f"{bg} {n:>2} {RESET}"


def print_roulette_table():
    print("       " + " ".join(chip(3 + 3 * c) for c in range(12)) + "   c3")
    print(f"  {chip(0)} " + " ".join(chip(2 + 3 * c) for c in range(12)) + "   c2")
    print("       " + " ".join(chip(1 + 3 * c) for c in range(12)) + "   c1")
    print(f"\n          d1 (1-12){' ' * 8}d2 (13-24){' ' * 8}d3 (25-36)")
    print(f"      low (1-18)   even   {RED}red{RESET}   black   odd   high (19-36)")


def parse_bet(text):
    parts = text.split()
    if len(parts) != 2 or not parts[1].isdigit() or int(parts[1]) < 1:
        return None
    key = parts[0]
    if key in BET_KEYS or (key.isdigit() and 0 <= int(key) <= 36):
        return (str(int(key)) if key.isdigit() else key), int(parts[1])
    return None


def payout(key, n):
    """Profit multiplier if the bet wins, else None."""
    if key.isdigit():
        return 35 if int(key) == n else None
    wins = {
        "red": color_of(n) == "red", "black": color_of(n) == "black",
        "even": n != 0 and n % 2 == 0, "odd": n % 2 == 1,
        "low": 1 <= n <= 18, "high": 19 <= n <= 36,
        "d1": 1 <= n <= 12, "d2": 13 <= n <= 24, "d3": 25 <= n <= 36,
        "c1": n != 0 and n % 3 == 1, "c2": n != 0 and n % 3 == 2, "c3": n != 0 and n % 3 == 0,
    }[key]
    if not wins:
        return None
    return 2 if key[0] in "dc" else 1


def spin_wheel(money, bets, history):
    n = random.SystemRandom().randrange(37)
    print()
    for i in range(26):
        print(f"\r  Spinning...  {chip(random.randrange(37))}  ", end="", flush=True)
        time.sleep(0.03 + i * 0.007)
    print(f"\r  The ball lands on  {chip(n)}  {color_of(n).upper()}        \n")
    history.append(n)
    net = 0
    for key, amt in bets.items():
        mult = payout(key, n)
        if mult is None:
            net -= amt
            print(f"  {RED}✗ {key} ${amt}: lost{RESET}")
        else:
            net += amt * mult
            print(f"  {GREEN}✓ {key} ${amt}: won ${amt * mult}{RESET}")
    color = GREEN if net > 0 else RED if net < 0 else YELLOW
    print(f"\n  {color}Net result: {'+' if net >= 0 else '-'}${abs(net)}{RESET}")
    ask("\nPress Enter to continue...")
    return money + net


def roulette_session(money):
    history, last, bets = [], {}, {}
    while money > 0:
        staked = sum(bets.values())
        header("ROULETTE", money, f"   Staked: {YELLOW}${staked}{RESET}")
        print_roulette_table()
        if history:
            print("\n  Last spins: " + " ".join(chip(n) for n in history[-10:]))
        if bets:
            print("\n  Your bets: " + ", ".join(f"{k} ${a}" for k, a in bets.items()))
        print(f"\n{DIM}  Bet: '<where> <amount>'  e.g. 'red 20', '17 5', 'd2 10', 'c1 10'"
              f"\n  Payouts: number 35:1, dozen/column 2:1, others 1:1"
              f"\n  Other: spin (or Enter) · r repeat last · clear · m menu{RESET}\n")
        cmd = ask("roulette> ")
        if cmd in ("m", "menu", "back"):
            return money
        if cmd == "clear":
            bets = {}
        elif cmd == "r":
            if last and sum(last.values()) <= money:
                bets = dict(last)
            else:
                print("Nothing to repeat (or not enough money).")
                time.sleep(1.2)
        elif cmd in ("", "spin"):
            if bets:
                money = spin_wheel(money, bets, history)
                last, bets = dict(bets), {}
        else:
            bet = parse_bet(cmd)
            if not bet:
                print("Invalid bet. Try 'red 20' or '17 5'.")
                time.sleep(1.2)
            elif staked + bet[1] > money:
                print("Not enough money for that bet.")
                time.sleep(1.2)
            else:
                bets[bet[0]] = bets.get(bet[0], 0) + bet[1]
    return money
