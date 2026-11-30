#!/usr/bin/env python3
"""Terminal Casino: Blackjack, Poker, Roulette and Slots.
Shared bankroll, plain terminal cards, no dependencies.  Run: python3 casino.py"""
import json
import os
import random
import re
import shutil
import sys
import time
from collections import Counter
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace

os.system("")  # enables ANSI colors on Windows terminals

RESET, RED, GREEN, YELLOW, CYAN, DIM, BOLD = (
    "\033[0m", "\033[91m", "\033[92m", "\033[93m", "\033[96m", "\033[2m", "\033[1m")

SUITS = ["♠", "♥", "♦", "♣"]
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
START_MONEY = 500
SAVE_PATH = Path.home() / ".terminal_casino.json"


class BackToMenu(Exception):
    pass


# ───────────────────────── shared helpers ─────────────────────────
ANSI_RE = re.compile(r"\033\[[0-9;]*m")


def vis_len(text):
    return len(ANSI_RE.sub("", text))


def term_size():
    return shutil.get_terminal_size((80, 40))


def clear():
    print("\033[2J\033[H", end="")


def header(title, money, extra="", label="Money"):
    clear()
    print(f"{BOLD}{YELLOW}♠ ♥  {title}  ♦ ♣{RESET}    {label}: {GREEN}${money}{RESET}{extra}\n")


def ask(prompt, valid=None):
    while True:
        try:
            ans = input(prompt).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nThanks for playing!")
            sys.exit(0)
        if valid is None or ans in valid:
            return ans


def ask_amount(prompt, lo, hi):
    while True:
        ans = ask(prompt)
        if ans in ("m", "q"):
            raise BackToMenu
        if ans.isdigit() and lo <= int(ans) <= hi:
            return int(ans)
        print(f"Enter a number between {lo} and {hi} (or 'm' for menu).")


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


# ───────────────────────── BLACKJACK ─────────────────────────
DECKS = 6
MAX_HANDS = 4  # maximum hands after (re-)splitting


def new_shoe():
    shoe = [(r, s) for r in RANKS for s in SUITS] * DECKS
    random.shuffle(shoe)
    return shoe


def bj_value(cards):
    total, aces = 0, 0
    for r, _ in cards:
        if r == "A":
            total += 11
            aces += 1
        elif r in ("J", "Q", "K", "10"):
            total += 10
        else:
            total += int(r)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


def is_blackjack(cards):
    return len(cards) == 2 and bj_value(cards) == 21


def bj_card_value(card):
    r = card[0]
    return 11 if r == "A" else 10 if r in ("J", "Q", "K", "10") else int(r)


def hand_block(idx, h, hands, active):
    label = "You" if len(hands) == 1 else f"Hand {idx + 1}"
    v = bj_value(h["cards"])
    bust = f" {RED}BUST{RESET}" if v > 21 else ""
    arrow = f" {YELLOW}◀{RESET}" if (active == idx and len(hands) > 1) else ""
    head = f"  {BOLD}{label}{RESET} ({v}) ${h['bet']}{bust}{arrow}"
    return [head] + render(h["cards"]).split("\n")


def bj_screen(hands, dealer, money, hide_dealer, active=None):
    total = sum(h["bet"] for h in hands)
    header("BLACKJACK", money, f"   Bet: {YELLOW}${total}{RESET}")
    dv = "?" if hide_dealer else bj_value(dealer)
    print(f"{BOLD}Dealer{RESET} ({dv})")
    print(render(dealer, hidden={1} if hide_dealer else ()))
    # All hands are shown with full cards, side by side when the terminal is wide enough
    blocks = [hand_block(i, h, hands, active) for i, h in enumerate(hands)]
    cols = term_size().columns
    rows, cur, width = [], [], 0
    for blk in blocks:
        w = max(vis_len(line) for line in blk)
        if cur and width + 3 + w > cols:
            rows.append(cur)
            cur, width = [], 0
        cur.append((blk, w))
        width += w + (3 if len(cur) > 1 else 0)
    if cur:
        rows.append(cur)
    for row in rows:
        print()
        for n in range(max(len(blk) for blk, _ in row)):
            parts = []
            for blk, w in row:
                line = blk[n] if n < len(blk) else ""
                parts.append(line + " " * (w - vis_len(line)))
            print("   ".join(parts).rstrip())
    print()


def bj_round(shoe, money):
    if len(shoe) < 52:  # reshuffle only between rounds, never mid-hand
        shoe[:] = new_shoe()
    header("BLACKJACK", money)
    bet = ask_amount(f"Place your bet (1-{money}, 'm' = menu): ", 1, money)
    player = [shoe.pop(), shoe.pop()]
    dealer = [shoe.pop(), shoe.pop()]
    hands = [{"cards": player, "bet": bet}]

    if is_blackjack(player) or is_blackjack(dealer):
        bj_screen(hands, dealer, money, False)
        if is_blackjack(player) and is_blackjack(dealer):
            print(f"{YELLOW}Both have Blackjack. Push.{RESET}")
            return money
        if is_blackjack(player):
            win = int(bet * 1.5)
            print(f"{GREEN}BLACKJACK! You win ${win}!{RESET}")
            return money + win
        print(f"{RED}Dealer has Blackjack. You lose ${bet}.{RESET}")
        return money - bet

    # Player turn (you can split up to MAX_HANDS hands)
    i = 0
    while i < len(hands):
        h = hands[i]
        first, restart = True, False
        while True:
            bj_screen(hands, dealer, money, True, active=i)
            if bj_value(h["cards"]) >= 21 or h.get("one_card"):
                break
            committed = sum(x["bet"] for x in hands)
            can_afford = money >= committed + h["bet"]
            options, label = ["h", "s"], "[H]it  [S]tand"
            if first and len(h["cards"]) == 2 and can_afford:
                options.append("d")
                label += "  [D]ouble"
                if (len(hands) < MAX_HANDS
                        and bj_card_value(h["cards"][0]) == bj_card_value(h["cards"][1])):
                    options.append("p")
                    label += "  S[P]lit"
            choice = ask(label + " > ", options)
            if choice == "h":
                h["cards"].append(shoe.pop())
                first = False
            elif choice == "s":
                break
            elif choice == "d":
                h["bet"] *= 2
                h["cards"].append(shoe.pop())
                bj_screen(hands, dealer, money, True, active=i)
                break
            else:  # split
                c1, c2 = h["cards"]
                aces = c1[0] == "A"  # split aces get one card each and can't be re-split
                hands[i:i + 1] = [
                    {"cards": [c1, shoe.pop()], "bet": h["bet"], "one_card": aces},
                    {"cards": [c2, shoe.pop()], "bet": h["bet"], "one_card": aces},
                ]
                restart = True
                break
        if not restart:
            i += 1

    # Dealer turn (only needed if some hand is still alive)
    alive = any(bj_value(x["cards"]) <= 21 for x in hands)
    bj_screen(hands, dealer, money, False)
    while alive and bj_value(dealer) < 17:
        ask(f"{DIM}Press Enter for dealer's next card...{RESET}")
        dealer.append(shoe.pop())
        bj_screen(hands, dealer, money, False)

    # Settle every hand
    d, net = bj_value(dealer), 0
    for idx, h in enumerate(hands):
        p, b = bj_value(h["cards"]), h["bet"]
        tag = f"Hand {idx + 1}: " if len(hands) > 1 else ""
        if p > 21:
            net -= b
            print(f"{RED}{tag}Bust! You lose ${b}.{RESET}")
        elif d > 21 or p > d:
            net += b
            print(f"{GREEN}{tag}{'Dealer busts! ' if d > 21 else ''}You win ${b}!{RESET}")
        elif p < d:
            net -= b
            print(f"{RED}{tag}Dealer wins. You lose ${b}.{RESET}")
        else:
            print(f"{YELLOW}{tag}Push. Bet returned.{RESET}")
    if len(hands) > 1:
        color = GREEN if net > 0 else RED if net < 0 else YELLOW
        print(f"\n{color}Total: {'+' if net >= 0 else '-'}${abs(net)}{RESET}")
    return money + net


def blackjack_session(shoe, money):
    while money > 0:
        try:
            money = bj_round(shoe, money)
        except BackToMenu:
            break
        if money <= 0:
            break
        if ask("\nEnter = next round, m = menu > ") == "m":
            break
    return money


# ───────────────────────── POKER (Texas Hold'em, no-limit) ─────────────────────────
SB, BB, MAX_RAISES = 5, 10, 6
MC_TRIALS = (70, 140)  # random number of simulations per bot decision
RANK_VAL = {r: i for i, r in enumerate(RANKS[1:] + ["A"], 2)}
HAND_NAMES = ["High card", "Pair", "Two pair", "Three of a kind", "Straight",
              "Flush", "Full house", "Four of a kind", "Straight flush"]
FULL_DECK = [(r, s) for r in RANKS for s in SUITS]


def eval5(cards):
    vals = sorted((RANK_VAL[r] for r, _ in cards), reverse=True)
    flush = len({s for _, s in cards}) == 1
    groups = sorted(Counter(vals).items(), key=lambda x: (x[1], x[0]), reverse=True)
    ordered = [v for v, _ in groups]
    shape = [c for _, c in groups]
    uniq = sorted(set(vals), reverse=True)
    straight = None
    if len(uniq) == 5:
        if uniq[0] - uniq[4] == 4:
            straight = uniq[0]
        elif uniq == [14, 5, 4, 3, 2]:
            straight = 5
    if straight and flush:
        return (8, [straight])
    if shape == [4, 1]:
        return (7, ordered)
    if shape == [3, 2]:
        return (6, ordered)
    if flush:
        return (5, vals)
    if straight:
        return (4, [straight])
    if shape == [3, 1, 1]:
        return (3, ordered)
    if shape == [2, 2, 1]:
        return (2, ordered)
    if shape == [2, 1, 1, 1]:
        return (1, ordered)
    return (0, vals)


def best_hand(cards):
    return max(eval5(c) for c in combinations(cards, 5))


def hand_name(score):
    if score[0] == 8 and score[1][0] == 14:
        return "Royal flush"
    return HAND_NAMES[score[0]]


def equity(hand, board, n_opp, trials):
    """Monte Carlo win probability against n_opp random hands (handles draws automatically)."""
    known = set(hand + board)
    pool = [c for c in FULL_DECK if c not in known]
    need = 5 - len(board)
    wins = 0.0
    for _ in range(trials):
        draw = random.sample(pool, need + 2 * n_opp)
        full = board + draw[:need]
        mine = best_hand(hand + full)
        other = max(best_hand(draw[need + 2 * i:need + 2 * i + 2] + full) for i in range(n_opp))
        if mine > other:
            wins += 1
        elif mine == other:
            wins += 0.5
    return wins / trials


# Bot personalities: every trait is random, drifts over time, and is fully re-rolled every few hands.
TRAIT_RANGES = {
    "tight": (0.0, 1.0),    # how selective it is
    "aggr": (0.15, 0.95),   # how often it raises instead of calling
    "bluff": (0.0, 0.2),    # how often it bluffs
    "trap": (0.0, 0.3),     # how often it slow-plays monsters
    "watch": (0.0, 1.0),    # how much it adapts to YOUR style
    "bigbet": (0.4, 1.2),   # preferred bet size (fraction of the pot)
}


def roll_traits():
    return {k: random.uniform(lo, hi) for k, (lo, hi) in TRAIT_RANGES.items()}


class Seat:
    def __init__(self, name, stack, human=False):
        self.name, self.stack, self.human = name, stack, human
        self.traits = roll_traits()
        self.rotate = random.randint(4, 9)  # hands until a full personality re-roll
        self.tilt = 0                       # hands of "tilt" left after a big loss
        self.reset()

    def reset(self):
        self.hand, self.folded, self.allin = [], False, False
        self.bet = self.total = 0


def evolve_bots(players, before):
    """Between hands: random drift, re-rolls and tilt, so no fixed patterns can be learned."""
    for p in players[1:]:
        lost = before[p.name] - p.stack
        if lost >= 4 * BB and lost > 0.4 * before[p.name]:
            p.tilt = random.randint(2, 4)
        elif p.tilt > 0:
            p.tilt -= 1
        p.rotate -= 1
        if p.rotate <= 0:
            p.traits, p.rotate = roll_traits(), random.randint(4, 9)
        elif random.random() < 0.3:
            k = random.choice(list(p.traits))
            lo, hi = TRAIT_RANGES[k]
            p.traits[k] = min(hi, max(lo, p.traits[k] + random.uniform(-0.2, 0.2) * (hi - lo)))


def put(p, amt):
    amt = min(amt, p.stack)
    p.stack -= amt
    p.bet += amt
    p.total += amt
    if p.stack == 0:
        p.allin = True
    return amt


def bot_raise_to(p, g, pot, board, t):
    """Random, hand-independent-looking bet sizing."""
    to_call = g.current - p.bet
    min_to = g.current + g.last_raise
    if not board:
        if g.current <= BB:
            target = BB * random.choice([2.5, 3, 3, 3.5, 4])
        else:
            target = g.current * random.uniform(2.2, 3.1)
    else:
        target = g.current + t["bigbet"] * random.uniform(0.6, 1.25) * (pot + to_call)
    target = max(min_to, int(round(target / 5) * 5))
    cap = p.bet + p.stack
    if target >= 0.65 * cap:
        target = cap  # commit the stack
    return min(target, cap)


def bot_decide(p, g, players, board, dealer):
    n = len(players)
    live = [x for x in players if not x.folded]
    n_opp = len(live) - 1
    to_call = g.current - p.bet
    pot = sum(x.total for x in players)
    t = dict(p.traits)
    if p.tilt > 0:  # tilted bots play looser and wilder
        t["aggr"] = min(1.0, t["aggr"] + 0.25)
        t["bluff"] += 0.06
        t["tight"] = max(0.0, t["tight"] - 0.25)

    e = equity(p.hand, board, min(n_opp, 3), random.randint(*MC_TRIALS)) + random.gauss(0, 0.04)
    k = (players.index(p) - dealer) % n  # position: button acts last (best), small blind first
    posq = ((k - 1) % n) / (n - 1)
    e += (posq - 0.5) * 0.08
    margin = e - 1 / len(live)
    tight_shift = (t["tight"] - 0.5) * 0.10

    # Adapt to the human's observed style (each bot pays a different amount of attention)
    m = g.model
    raise_freq = m.raises / max(m.acts, 1)
    fold_freq = min(1.0, m.folds / max(m.faced, 1))
    if not players[0].folded:
        if n_opp == 1 and to_call == 0:
            t["bluff"] += t["watch"] * max(0.0, fold_freq - 0.35) * 0.4
        if g.last_raiser is players[0] and to_call > 0:
            tight_shift -= t["watch"] * max(0.0, raise_freq - 0.3) * 0.25
            tight_shift += t["watch"] * max(0.0, 0.2 - raise_freq) * 0.3

    can_raise = g.raises < MAX_RAISES and p.stack > to_call
    if to_call == 0:
        raise_p = 0.0
        if margin > 0.12 + tight_shift:
            raise_p = min(0.95, 0.35 + t["aggr"] * 0.6 + margin)
            if margin > 0.3:
                raise_p *= 1 - t["trap"]  # slow-play monsters sometimes
        elif random.random() < t["bluff"] * (1.3 if n_opp <= 1 else 0.6):
            raise_p = 1.0
        if can_raise and random.random() < raise_p:
            return "r", bot_raise_to(p, g, pot, board, t)
        return "c", 0

    req = to_call / (pot + to_call)
    if len(board) <= 3:
        req *= 0.78  # implied odds
    elif len(board) == 4:
        req *= 0.9
    if to_call >= p.stack:
        req += 0.03
    need = req + tight_shift
    wants_raise = ((margin > 0.22 + tight_shift and random.random() < 0.25 + 0.6 * t["aggr"])
                   or random.random() < t["bluff"] * 0.45)
    if can_raise and wants_raise:
        return "r", bot_raise_to(p, g, pot, board, t)
    if e >= need:
        return "c", 0
    if random.random() < t["bluff"] * 0.3 and to_call <= 0.15 * (pot + to_call):
        return "c", 0  # speculative float
    return "f", 0


def side_pots(players):
    pots, prev = [], 0
    for lv in sorted({p.total for p in players if p.total > 0}):
        amt = sum(min(p.total, lv) - min(p.total, prev) for p in players)
        elig = [p for p in players if not p.folded and p.total >= lv]
        if not elig and pots:
            pots[-1] = (pots[-1][0] + amt, pots[-1][1])
        else:
            pots.append((amt, elig))
        prev = lv
    return pots


def render_table(players, board, dealer, g, reveal=False):
    you = players[0]
    clear()
    pot = sum(p.total for p in players)
    print(f"{BOLD}{YELLOW}♠ ♥  POKER  ♦ ♣{RESET}   Blinds ${SB}/${BB}   Pot: {GREEN}${pot}{RESET}\n")
    for i, p in enumerate(players):
        tag = " (D)" if i == dealer else "    "
        st = (f"{RED}FOLDED{RESET}" if p.folded else
              f"{YELLOW}ALL-IN{RESET}" if p.allin else "")
        cards = "" if (p.human or p.folded or reveal) else f"{CYAN}[▒▒] [▒▒]{RESET}"
        print(f"  {p.name:<5}{tag} stack ${p.stack:<6} bet ${p.bet:<5} {cards} {st}")
    print(f"\n{BOLD}Community cards{RESET}")
    print(render(board, 5))
    if reveal:
        for p in players[1:]:
            if not p.folded:
                print(f"\n{BOLD}{p.name}{RESET}: {hand_name(best_hand(p.hand + board))}")
                print(render(p.hand))
    extra = ""
    if board and not you.folded:
        extra = f" — {hand_name(best_hand(you.hand + board))}"
    print(f"\n{BOLD}Your hand{RESET}{extra}")
    print(render(you.hand))
    if g.log:
        print("\n" + "\n".join("  " + line for line in g.log[-6:]))
    print()


def human_action(p, g, players, board, dealer):
    to_call = g.current - p.bet
    can_raise = g.raises < MAX_RAISES and p.stack > to_call
    pot = sum(x.total for x in players)
    hi = p.bet + p.stack
    lo = min(g.current + g.last_raise, hi)
    opts = ["f", "c"]
    label = "[F]old  " + (f"[C]all ${min(to_call, p.stack)}" if to_call else "[C]heck")
    if can_raise:
        opts += ["r", "a"]
        label += f"  [R]aise  [A]ll-in ${p.stack}"
    render_table(players, board, dealer, g)
    while True:
        a = ask(label + " > ", opts)
        if a != "r":
            return a, None
        half = max(lo, min(hi, g.current + (pot + to_call) // 2))
        full = max(lo, min(hi, g.current + pot + to_call))
        hint = f"min ${lo} · h = ½ pot ${half} · p = pot ${full} · a = all-in ${hi} · Enter = back"
        ans = ask(f"Raise to ${lo}-${hi}  ({hint}) > ")
        if ans == "":
            continue
        if ans == "a":
            return "a", None
        amt = half if ans == "h" else full if ans == "p" else int(ans) if ans.isdigit() else None
        if amt is not None and lo <= amt <= hi:
            return "r", amt
        print("Invalid amount.")


def betting_round(players, g, start, board, street, dealer):
    n = len(players)
    live = [p for p in players if not p.folded]
    act = [p for p in live if not p.allin]
    if len(live) == 1 or not act or (len(act) == 1 and act[0].bet >= g.current):
        return
    order = [players[(start + i) % n] for i in range(n)]
    pending = [p for p in order if not p.folded and not p.allin]
    g.raises, g.last_raise, g.last_raiser = 0, BB, None
    while pending:
        p = pending.pop(0)
        if p.folded or p.allin:
            continue
        if sum(1 for x in players if not x.folded) == 1:
            return
        to_call = g.current - p.bet
        if p.human:
            a, target = human_action(p, g, players, board, dealer)
        else:
            if not players[0].folded:
                time.sleep(random.uniform(0.5, 1.3))  # random "thinking" time: no timing tells
            a, target = bot_decide(p, g, players, board, dealer)
        if a == "a":
            a, target = "r", p.bet + p.stack
        if p.human:
            m = g.model
            m.acts += 1
            if to_call > 0:
                m.faced += 1
            if a == "f":
                m.folds += 1
            if a == "r" and target > g.current:
                m.raises += 1

        if a == "f":
            p.folded = True
            g.log.append(f"{p.name} folds")
        elif a == "c":
            amt = put(p, min(to_call, p.stack))
            g.log.append(f"{p.name} checks" if to_call == 0 else
                         f"{p.name} calls ${amt}" + (" (all-in)" if p.allin else ""))
        else:
            old = g.current
            put(p, min(target - p.bet, p.stack))
            if p.bet > g.current:
                if p.bet - old >= g.last_raise:
                    g.last_raise = p.bet - old
                g.current = p.bet
                g.raises += 1
                g.last_raiser = p
                idx = order.index(p)
                pending = [x for x in order[idx + 1:] + order[:idx]
                           if not x.folded and not x.allin]
                verb = "bets" if old == 0 else "raises to"
                g.log.append(f"{p.name} {verb} ${p.bet}" + (" (all-in)" if p.allin else ""))
            else:
                g.log.append(f"{p.name} calls ${p.bet - (g.current - to_call)} (all-in)")
        if not p.human and not players[0].folded:
            render_table(players, board, dealer, g)
            time.sleep(0.5)


def play_hand(players, dealer, model):
    deck = new_deck()
    n = len(players)
    for p in players:
        p.reset()
        p.hand = [deck.pop(), deck.pop()]
    g = SimpleNamespace(current=0, raises=0, last_raise=BB, last_raiser=None, log=[], model=model)
    sb, bb = (dealer + 1) % n, (dealer + 2) % n
    put(players[sb], SB)
    put(players[bb], BB)
    g.current = BB
    g.log += [f"{players[sb].name} posts small blind ${SB}",
              f"{players[bb].name} posts big blind ${BB}"]
    board = []
    for si, (label, ncards) in enumerate([("Pre-flop", 0), ("Flop", 3), ("Turn", 1), ("River", 1)]):
        if si > 0:
            for p in players:
                p.bet = 0
            g.current = 0
            board += [deck.pop() for _ in range(ncards)]
            g.log.append(f"── {label} ──")
        start = (bb + 1) % n if si == 0 else (dealer + 1) % n
        betting_round(players, g, start, board, si, dealer)
        if sum(1 for p in players if not p.folded) == 1:
            break

    live = [p for p in players if not p.folded]
    gains = {p.name: 0 for p in players}
    pot = sum(p.total for p in players)
    lines = []
    if len(live) == 1:
        gains[live[0].name] = pot
        lines.append(f"{live[0].name} wins ${pot} (everyone else folded)")
        render_table(players, board, dealer, g)
    else:
        scores = {p.name: best_hand(p.hand + board) for p in live}
        for amt, elig in side_pots(players):
            top = max(scores[p.name] for p in elig)
            winners = [p for p in elig if scores[p.name] == top]
            share, rem = divmod(amt, len(winners))
            for i, w in enumerate(winners):
                gains[w.name] += share + (rem if i == 0 else 0)
        for p in players:
            if gains[p.name] > 0:
                lines.append(f"{GREEN}{p.name} wins ${gains[p.name]} with {hand_name(scores[p.name])}{RESET}")
        for p in live:
            if gains[p.name] == 0:
                lines.append(f"{DIM}{p.name} had {hand_name(scores[p.name])}{RESET}")
        render_table(players, board, dealer, g, reveal=True)
    for ln in lines:
        print(f"  {ln if ln.startswith(chr(27)) else GREEN + ln + RESET}")
    you = players[0]
    net = gains[you.name] - you.total
    color = GREEN if net > 0 else RED if net < 0 else YELLOW
    print(f"\n  {color}You {'won' if net >= 0 else 'lost'} ${abs(net)} this hand.{RESET}")
    for p in players:
        p.stack += gains[p.name]


def poker_session(money):
    header("POKER", money)
    print(f"  No-limit Hold'em. Blinds ${SB}/${BB}. The opponents' styles change at random.\n")
    lo = min(100, money)
    try:
        buyin = ask_amount(f"Buy-in (${lo}-${money}, 'm' = menu): ", lo, money)
    except BackToMenu:
        return money
    money -= buyin
    players = [Seat("You", buyin, True), Seat("Ava", buyin), Seat("Max", buyin), Seat("Zoe", buyin)]
    model = SimpleNamespace(acts=4, raises=1, faced=3, folds=1)  # priors about how you play
    dealer = 0
    while True:
        for p in players[1:]:
            if p.stack < BB:
                p.stack = buyin  # bots rebuy
        if players[0].stack < BB:
            print(f"\n{RED}You're out of chips at this table.{RESET}")
            ask("Press Enter to return to the menu...")
            break
        before = {p.name: p.stack for p in players}
        play_hand(players, dealer, model)
        evolve_bots(players, before)
        dealer = (dealer + 1) % len(players)
        if ask("\nEnter = next hand, q = cash out > ") == "q":
            break
    return money + players[0].stack


# ───────────────────────── ROULETTE ─────────────────────────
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


# ───────────────────────── SLOTS ─────────────────────────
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


# ───────────────────────── SAVE FILE & STATS ─────────────────────────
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


# ───────────────────────── MAIN MENU ─────────────────────────
def main():
    data = load_save()
    money = data["money"]
    shoe = new_shoe()
    games = {
        "1": ("blackjack", lambda m: blackjack_session(shoe, m)),
        "2": ("poker", poker_session),
        "3": ("roulette", roulette_session),
        "4": ("slots", slots_session),
    }
    while True:
        if money <= 0:
            header("CASINO", 0)
            print(f"  {RED}You're broke!{RESET}")
            ask("  Press Enter to get a fresh $%d bankroll..." % START_MONEY)
            money = data["money"] = START_MONEY
            write_save(data)
        header("CASINO", money)
        print("  [1] Blackjack\n  [2] Poker\n  [3] Roulette\n  [4] Slots\n  [s] Stats\n  [r] Reset save\n  [q] Quit\n")
        choice = ask("Choose > ", {"1", "2", "3", "4", "s", "r", "q"})
        if choice == "q":
            data["money"] = money
            write_save(data)
            print(f"Thanks for playing! You leave with ${money}. (Progress saved)")
            return
        if choice == "s":
            show_stats(data)
        elif choice == "r":
            if ask("Erase bankroll and stats? Type 'y' to confirm > ") == "y":
                data = {"money": START_MONEY, "peak": START_MONEY, "stats": {}}
                money = START_MONEY
                write_save(data)
        else:
            game, play = games[choice]
            before = money
            money = play(money)
            record(data, game, money - before, money)


if __name__ == "__main__":
    main()