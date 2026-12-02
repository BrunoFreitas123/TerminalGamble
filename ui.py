"""Shared terminal helpers: colors, screen drawing and input prompts."""
import os
import re
import shutil
import sys

os.system("")  # enables ANSI colors on Windows terminals

RESET, RED, GREEN, YELLOW, CYAN, DIM, BOLD = (
    "\033[0m", "\033[91m", "\033[92m", "\033[93m", "\033[96m", "\033[2m", "\033[1m")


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
