"""Slots: three reels, one payline."""
import random
import time

from ui import RESET, RED, GREEN, YELLOW, DIM, BOLD, ask, header

SLOT_WEIGHTS = {"7": 1, "★": 2, "BAR": 3, "♦": 4, "♥": 5, "♣": 6}
SLOT_TRIPLE = {"7": 500, "★": 100, "BAR": 40, "♦": 20, "♥": 12, "♣": 9}  # ~92.6% return
SLOT_PAIR = 1  # first two reels match: bet returned
SLOT_COLORS = {"7": "\033[91;1m", "★": "\033[93;1m", "BAR": "\033[96;1m",
               "♦": "\033[91m", "♥": "\033[95m", "♣": "\033[92m"}


def make_strips():
    strips = []
    for seed in (11, 22, 33):
        strip = [sym for sym, w in SLOT_WEIGHTS.items() for _ in range(w)]
        random.Random(seed).shuffle(strip)
        strips.append(strip)
    return strips


SLOT_STRIPS = make_strips()
SLOT_N = len(SLOT_STRIPS[0])


def slot_cell(sym):
    return f"{SLOT_COLORS[sym]}{sym.center(7)}{RESET}"


def draw_reels(stops):
    """Draws a 7-line machine; the middle row is the payline."""
    def row(offset, mark=False):
        cells = "║".join(slot_cell(SLOT_STRIPS[i][(stops[i] + offset) % SLOT_N]) for i in range(3))
        return (f"{YELLOW}▶{RESET}" if mark else " ") + f" ║{cells}║" + (f" {YELLOW}◀{RESET}" if mark else "")
    sep = "  ╠═══════╬═══════╬═══════╣"
    print("  ╔═══════╦═══════╦═══════╗")
    print(row(-1))
    print(sep)
    print(row(0, True))
    print(sep)
    print(row(1))
    print("  ╚═══════╩═══════╩═══════╝")


def slot_paytable():
    trip = " · ".join(f"{s}{s}{s} {m}x" for s, m in SLOT_TRIPLE.items())
    return f"{DIM}  {trip}\n  First two reels match: bet returned{RESET}\n"


def slot_screen(money, bet=None):
    header("SLOTS", money, f"   Bet: {YELLOW}${bet}{RESET}" if bet else "")
    print(slot_paytable())


def slots_session(money):
    rng = random.SystemRandom()
    stops = [rng.randrange(SLOT_N) for _ in range(3)]
    bet, msg = 0, ""
    while money > 0:
        slot_screen(money)
        draw_reels(stops)
        print("\n" + msg + ("\n" if msg else ""))
        hint = f"Enter = spin ${bet} again · " if 0 < bet <= money else ""
        ans = ask(f"{hint}bet 1-{money} · 'm' = menu > ")
        if ans in ("m", "q"):
            break
        if ans == "" and 0 < bet <= money:
            pass
        elif ans.isdigit() and 1 <= int(ans) <= money:
            bet = int(ans)
        else:
            msg = f"{RED}Enter a bet between 1 and {money}.{RESET}"
            continue

        final = [rng.randrange(SLOT_N) for _ in range(3)]
        stop_at = (10, 18, 26)
        slot_screen(money, bet)
        for frame in range(27):
            cur = [final[i] if frame >= stop_at[i] else rng.randrange(SLOT_N) for i in range(3)]
            draw_reels(cur)
            if frame < 26:
                print("\033[7A", end="")
                time.sleep(0.05 + frame * 0.004)
        stops = final
        line = [SLOT_STRIPS[i][stops[i]] for i in range(3)]
        if line[0] == line[1] == line[2]:
            mult = SLOT_TRIPLE[line[0]]
        elif line[0] == line[1]:
            mult = SLOT_PAIR
        else:
            mult = 0
        net = bet * mult - bet
        money += net
        if mult == 0:
            msg = f"{RED}No win. You lose ${bet}.{RESET}"
        elif net == 0:
            msg = f"{YELLOW}Two of a kind: bet returned.{RESET}"
        elif mult >= 100:
            msg = f"{GREEN}{BOLD}★ JACKPOT! {line[0]} {line[0]} {line[0]} pays {mult}x: you win ${net}! ★{RESET}"
        else:
            msg = f"{GREEN}{line[0]} {line[1]} {line[2]}  pays {mult}x: you win ${net}!{RESET}"
    if money <= 0:
        slot_screen(money)
        draw_reels(stops)
        print("\n" + msg + "\n")
        ask("Press Enter to continue...")
    return money
