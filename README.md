# Terminal Casino

A casino that runs in your terminal: **Blackjack**, **Poker**, **Roulette** and **Slots**.
All games share one bankroll, cards are drawn in plain text, and it needs no dependencies.

## Requirements

- Python 3.8+
- A terminal with UTF-8 and ANSI color support (about 80 columns wide or more)

## Run

```bash
git clone https://github.com/BrunoFreitas123/TerminalGamble.git
cd TerminalGamble
python3 casino.py
```

## Games

**Blackjack**
- 6-deck shoe, Blackjack pays 3:2, dealer draws until 17
- Hit, Stand, Double (on your first two cards) and Split (up to 4 hands)
- Split aces get one card each

**Poker (Texas Hold'em, no-limit)**
- You vs. 3 bots (Ava, Max, Zoe), blinds $5/$10
- Actions: Fold, Call/Check, Raise, All-in. When raising, type an amount, `h` (half pot), `p` (pot) or `a` (all-in)
- Bot styles change at random during the game, and they adapt to how you play
- Buy in from your bankroll (minimum $100) and cash out with `q`

**Roulette** (European, single zero)
- Bet with `<where> <amount>`: `red 20`, `17 5`, `d2 10`, `c1 10`
- Numbers pay 35:1, dozens and columns 2:1, everything else 1:1
- `spin` or Enter to spin, `r` to repeat the last bets, `clear` to remove bets

**Slots**
- Three reels, one payline
- Triples pay from 9x (♣♣♣) up to 500x (777)
- If the first two reels match, your bet is returned

## Bankroll and saving

- You start with $500, and if you go broke you get a fresh $500
- Progress and per-game stats are saved to `~/.terminal_casino.json`
- Use `[s]` in the menu for stats and `[r]` to reset the save

## Controls

Type `m` at any prompt to go back to the menu. `Ctrl+C` exits.
