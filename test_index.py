#!/usr/bin/env python3
"""Offline check of the menu index in the prompt. No game, no model.

Usage: ./test_index.py [seen.json]   a saved `overseer.lua look` result; without one a small made-up look is used.
"""
import json
import sys

import overseer

LOOK = {
    "options": [
        {"cmd": ["dig"], "text": "dig a 3x3 room", "menu": ["dig"]},
        {"cmd": ["dig", "tunnels"], "text": "tunnel north", "menu": ["dig", "tunnels"]},
        {"cmd": ["make", "x"], "text": "make wooden bucket", "menu": ["workshop tasks", "carpenter"]},
        {"cmd": ["job"], "text": "miners: one more dwarf", "menu": ["labor", "work details", "miners"]},
        {"cmd": ["wait"], "text": "do nothing and wait", "menu": []},
    ],
    "index": [
        {"menu": ["build", "workshops", "farming"], "name": "lay a 3x3 farm plot"},
        {"menu": ["build", "workshops", "farming"], "name": "fishery"},
        {"menu": ["build", "workshops"], "name": "carpenter"},
        {"menu": ["build"], "name": "trade depot"},
    ],
}


def main():
    look = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else LOOK
    lines = overseer.index_text(look)
    text = "\n".join(lines)
    print(text, f"\n({len(text)} chars, about {len(text) // 4} tokens)")
    # every building the look lists is in the index, spelled as listed
    for entry in look.get("index", []):
        assert entry["name"] in text, entry
        assert " > ".join(entry["menu"][1:]) in text or not entry["menu"][1:], entry
    # the first answer turns up in the prompt, ahead of the changing text
    prompt = overseer.prompt_for({**look, "population": 7, "stocks": {}, "buildings": {}, "rooms": [], "map": "",
                                  "situation": []}, {"population": 7, "idle": 0, "dead": []}, [], [], 1,
                                 listed=["dig"]) if len(sys.argv) > 2 else None
    if prompt:
        assert prompt.index(lines[0]) < prompt.index("Lessons from your notebook")
    if len(sys.argv) == 1:
        assert "build:\n  workshops > farming: lay a 3x3 farm plot, fishery" in text
        assert "dig (tunnels)" in text and "labor" in text and "miners" not in text
        assert "make wooden bucket" not in text and "workshop tasks" in text
        assert overseer.index_text({"options": [], "index": []}) == []
    print("ok")


main()
