#!/usr/bin/env python3
"""Terminal Casino: Blackjack, Poker, Roulette and Slots.
Shared bankroll, plain terminal cards, no dependencies.  Run: python3 casino.py"""
from games.blackjack import blackjack_session, new_shoe
from games.poker import poker_session
from games.roulette import roulette_session
from games.slots import slots_session
from save import START_MONEY, load_save, record, show_stats, write_save
from ui import RED, RESET, ask, header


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
