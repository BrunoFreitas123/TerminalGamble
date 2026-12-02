"""Deck and plain-terminal playing-card drawing, shared by Blackjack and Poker."""
import random

from ui import RESET, RED, CYAN, BOLD

SUITS = ["♠", "♥", "♦", "♣"]
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]


def new_deck():
    d = [(r, s) for r in RANKS for s in SUITS]
    random.shuffle(d)
    return d


# ───────────────────────── playing cards ─────────────────────────
# Plain terminal cards (no background): rank+suit in both corners and pips laid out like a real deck.
LP, CP, RP = 2, 4, 6  # pip columns inside the 9-wide card face
PIPS = {
    "A": [(2, CP)],
    "2": [(1, CP), (3, CP)],
    "3": [(1, CP), (2, CP), (3, CP)],
    "4": [(1, LP), (1, RP), (3, LP), (3, RP)],
    "5": [(1, LP), (1, RP), (2, CP), (3, LP), (3, RP)],
    "6": [(1, LP), (1, RP), (2, LP), (2, RP), (3, LP), (3, RP)],
    "7": [(1, LP), (1, RP), (2, LP), (2, CP), (2, RP), (3, LP), (3, RP)],
    "8": [(1, LP), (1, CP), (1, RP), (2, LP), (2, RP), (3, LP), (3, CP), (3, RP)],
    "9": [(r, c) for r in (1, 2, 3) for c in (LP, CP, RP)],
    "10": [(1, 1), (1, 3), (1, 5), (1, 7), (2, 3), (2, 5), (3, 1), (3, 3), (3, 5), (3, 7)],
}


def card_art(card, hidden=False):
    if hidden:
        return ["┌─────────┐"] + [f"│{CYAN}░░░░░░░░░{RESET}│"] * 5 + ["└─────────┘"]
    rank, suit = card
    col = RED if suit in "♥♦" else ""
    g = [[" "] * 9 for _ in range(5)]

    def put(r, c, text):
        for i, ch in enumerate(text):
            g[r][c + i] = ch

    put(0, 0, rank + suit)                    # top-left index
    put(4, 8 - len(rank), suit + rank)        # bottom-right index
    if rank in ("J", "Q", "K"):
        put(1, 2, "╭───╮")
        put(2, 2, "│" + suit + rank + suit + "│")
        put(3, 2, "╰───╯")
    else:
        for r, c in PIPS[rank]:
            put(r, c, suit)
    return (["┌─────────┐"]
            + [f"│{col}{BOLD}{''.join(row)}{RESET}│" for row in g]
            + ["└─────────┘"])


EMPTY_SLOT = ["╭┄┄┄┄┄┄┄┄┄╮"] + ["┆         ┆"] * 5 + ["╰┄┄┄┄┄┄┄┄┄╯"]


def render(cards, total=None, hidden=()):
    arts = [card_art(c, hidden=(i in hidden)) for i, c in enumerate(cards)]
    if total:
        arts += [EMPTY_SLOT] * (total - len(cards))
    return "\n".join("  " + " ".join(a[r] for a in arts) for r in range(7))
