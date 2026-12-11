#!/usr/bin/env python3
"""Answers to chat commands, built by code from the overseer's records. Chat text never reaches the model.

Usage: ./commands.py !why | !rules | !deaths | !stock | !news | !git     (prints the reply; not connected to chat yet)
"""
import json
import re
import sys

import rulebook
from overlay import HOME, MEMORIALS, deaths_in, fallen, fort_number, headlines, log_rows

LIMIT = 450  # a Twitch message holds 500 characters
SITE = "https://github.com/GameOctane/df-agent"


def why(rows, book):
    moves = [r for r in rows if "action" in r]
    if not moves:
        return "The overseer is still thinking about its first move."
    last = moves[-1]
    reason = {"procedure": "it is the next step in its own procedure",
              "rule": f"its own rule says so ({last['why']})"}.get(last["who"], f'"{last["why"]}"')
    refused = "" if last.get("ok", True) else " (refused)"
    return f"Day {last['day']}: {last['action']}{refused}, because {reason}"


def rules(rows, book):
    if not book["procedure"] and not book["rules"]:
        return "The rulebook is empty. It has not learned anything yet."
    text = f"Rulebook v{book['version']}."
    parts = [("Rules", f"if {r['stat']} {r['is']} {r['number']}: {rulebook.describe(r['do'])}") for r in book["rules"]]
    parts += [("New fort", rulebook.describe(a)) for a in book["procedure"]]
    section = None
    for number, (name, part) in enumerate(parts):
        more = f"{'.' if section else ''} {name}: {part}" if name != section else f"; {part}"
        if len(text + more) > LIMIT - 20:
            return text + f" (+{len(parts) - number} more)"
        text, section = text + more, name
    return text


def deaths(rows, book):
    found = deaths_in(rows)
    if not found:
        return "Nobody has died in this fort. Yet."
    latest = "; ".join(f"{name} ({cause})" for name, cause, _ in found[-3:])
    return f"{len(found)} dead. Latest: {latest}"


def source(rows, book):
    return f"The code, and the memorials of fallen forts: {SITE}"


def latest(rows, book):
    """!news: the last few events of this fort, and the newest chronicle, from the first year on."""
    items = headlines(rows)[-6:][::-1]
    told = sorted(MEMORIALS.glob("fort-*-*.md"), key=lambda p: p.stat().st_mtime)
    link = f"  Latest chronicle: {SITE}/blob/main/docs/memorials/{told[-1].name}" if told else ""
    text = " | ".join(f"Day {day}: {what}" for day, what, _ in items) or "Nothing to report yet."
    return text[:LIMIT - len(link)] + link


# what the stock is called in the game's words, in the order it is told; furniture counts only what is waiting
STOCK_NAMES = (("drink", "Drink"), ("food", "Food"), ("logs", "Logs"), ("seeds", "Seeds"), ("thrones", "Chairs"),
               ("tables", "Tables"), ("beds", "Beds"), ("doors", "Doors"), ("empty barrels", "Empty barrels"))


def stocks_now(rows):
    """{name: count}: what the overseer's last look found (stocks.json), else the latest value in the log's
    changes, which leaves out anything that has never changed. Nothing here asks the game."""
    found = {}
    for r in rows:
        for name, after in re.findall(r"(?:^|; )([a-z ]+?)(?: not yet placed)? \d+->(\d+)", r.get("changed", "")):
            found[name] = int(after)
    path = HOME / "stocks.json"
    try:
        saved = json.loads(path.read_text()) if path.exists() else {}
    except ValueError:  # mid-write
        saved = {}
    if saved:
        found = {**saved, "food": saved["meals"] + saved["raw food"]}
    elif "meals" in found and "raw food" in found:
        found["food"] = found["meals"] + found["raw food"]
    return found


def stock(rows, book):
    """!stock: what the fort has in store, short enough for one message."""
    have = stocks_now(rows)
    parts = [f"{label} {have[key]}" for key, label in STOCK_NAMES if key in have]
    if not parts:
        return "Nothing counted yet."
    return " \u00b7 ".join(parts) + ("  (furniture: not yet placed)" if any(k in have for k in ("thrones", "tables", "beds", "doors")) else "")


def news(seen, rows, book, number):
    """Big moments not yet announced. seen is remembered between calls; the first call only takes stock,
    so a restart does not repeat old news."""
    first = not seen
    if seen.get("fort") != number:
        seen.update(fort=number, dead=set(), record=False, over=False, told=set())
    out = []
    big = [(day, text) for day, text, rare in headlines(rows) if rare and (day, text) not in seen["told"]]
    seen["told"].update(big)
    if big:
        out.append(" | ".join(f"Day {day}: {text}" for day, text in big[-4:]))
    found = [d for d in deaths_in(rows) if d[0] not in seen["dead"]]
    seen["dead"].update(d[0] for d in found)
    if len(found) > 2:  # a bad day: one message, not a flood
        causes = ", ".join(sorted({cause for _, cause, _ in found}))
        out.append(f"\u2020 {len(found)} dwarves died ({causes})")
    else:
        out += [f"\u2020 {name} has died ({cause})" for name, cause, _ in found]
    version = book["version"]
    if version > seen.get("version", 0):
        thought = next((r["thought"] for r in reversed(rows) if r.get("thought") and "rethought" in r), "")
        if thought:
            out.append(f'It changed its rulebook (v{version}): "{thought}"  Type !rules to read it.')
    seen["version"] = version
    over = fallen(rows)
    best = max((f["days"] for f in book.get("forts", []) if f["fort"] != number), default=0)
    day = max((r["day"] for r in rows if "day" in r), default=0)
    if best and day > best and not seen["record"]:
        seen["record"] = True
        out.append(f"New record! Fort {number} has outlived every fort before it ({best} days).")
    if over and not seen["over"]:
        seen["over"] = True
        out.append(f"Fort {number} has fallen after {over[0]} days. {len(over[1])} dead.")
    return [] if first else [line[:LIMIT] for line in out]


def latest_news(seen):
    return news(seen, log_rows(), rulebook.load(), fort_number())


COMMANDS = {"!news": latest, "!why": why, "!rules": rules, "!deaths": deaths, "!git": source, "!stock": stock}


def answer(message):
    """The reply to a chat message, or None if it is not one of our commands."""
    words = message.split()
    command = COMMANDS.get(words[0].lower()) if words else None
    if not command:
        return None
    reply = command(log_rows(), rulebook.load())
    return reply if len(reply) <= LIMIT else reply[:LIMIT - 3] + "..."


if __name__ == "__main__":
    print(answer(" ".join(sys.argv[1:])) or "unknown command")
