"""Blackjack: 6-deck shoe, double down, splits up to 4 hands."""
import random

from cards import RANKS, SUITS, render
from ui import (RESET, RED, GREEN, YELLOW, DIM, BOLD,
                BackToMenu, ask, ask_amount, header, term_size, vis_len)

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
