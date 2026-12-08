#!/usr/bin/env python3
"""Answers to chat commands, built by code from the overseer's records. Chat text never reaches the model.

Usage: ./commands.py !why | !rules | !deaths      (prints the reply; not connected to chat yet)
"""
import sys

import rulebook
from overlay import log_rows

LIMIT = 450  # a Twitch message holds 500 characters


def why(rows, book):
    moves = [r for r in rows if "action" in r]
    if not moves:
        return "The overseer is still thinking about its first move."
    last = moves[-1]
    reason = {"procedure": "it is the next step in its own procedure",
              "rule": f"its own rule says so ({last['why']})"}.get(last["who"], f'"{last["why"]}"')
    return f"Day {last['day']}: {last['action']}, because {reason}"


def rules(rows, book):
    if not book["procedure"] and not book["rules"]:
        return "The rulebook is empty. It has not learned anything yet."
    steps = ", ".join(rulebook.describe(a) for a in book["procedure"])
    standing = "; ".join(f"if {r['stat']} {r['is']} {r['number']}: {rulebook.describe(r['do'])}"
                         for r in book["rules"])
    return f"Rulebook v{book['version']}. New fort: {steps or 'nothing'}. Rules: {standing or 'none'}"


def deaths(rows, book):
    found = [part.strip() for r in rows if "changed" in r for part in r["changed"].split(";") if " DIED (" in part]
    if not found:
        return "Nobody has died in this fort. Yet."
    latest = "; ".join(f"{d.split(',')[0]} ({d.rsplit('(', 1)[1].rstrip(')').lower()})" for d in found[-3:])
    return f"{len(found)} dead. Latest: {latest}"


def source(rows, book):
    return "The code, and the memorials of fallen forts: https://github.com/GameOctane/df-agent"


COMMANDS = {"!why": why, "!rules": rules, "!deaths": deaths, "!git": source}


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
