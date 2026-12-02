"""Poker: no-limit Texas Hold'em against three bots with shifting personalities."""
import random
import time
from collections import Counter
from itertools import combinations
from types import SimpleNamespace

from cards import RANKS, SUITS, new_deck, render
from ui import (RESET, RED, GREEN, YELLOW, CYAN, DIM, BOLD,
                BackToMenu, ask, ask_amount, clear, header)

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
