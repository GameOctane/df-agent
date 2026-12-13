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
        {"menu": ["build", "workshops", "farming"], "name": "fishery",
         "tasks": [["prepare a raw fish"], ["extract from raw fish"], ["catch live fish"]]},
        {"menu": ["build", "workshops", "farming"], "name": "still",
         "tasks": [["extract from plants"], ["brew drink from plant"], ["brew drink from fruit"], ["make mead"]]},
        {"menu": ["build", "workshops"], "name": "carpenter",
         "tasks": [["make wooden shield"], ["make wooden buckler"], ["make bed"], ["make bed", "wood"],
                   ["make wooden bucket"], ["make wooden cage"]]},
        {"menu": ["build", "workshops"], "name": "vermin catcher's shop", "tasks": []},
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
        assert all(task[0] in text for task in entry.get("tasks", [])[:3]), entry
        assert " > ".join(entry["menu"][1:]) in text or not entry["menu"][1:], entry
    # the first answer turns up in the prompt, ahead of the changing text
    prompt = overseer.prompt_for({**look, "population": 7, "stocks": {}, "buildings": {}, "rooms": [], "map": "",
                                  "situation": []}, {"population": 7, "idle": 0, "dead": []}, [], [], 1,
                                 listed=["dig"]) if len(sys.argv) > 2 else None
    if prompt:
        assert prompt.index(lines[0]) < prompt.index("Lessons from your notebook")
    if len(sys.argv) == 1:
        assert ("build:\n  workshops > farming: lay a 3x3 farm plot, fishery (prepare a raw fish, extract from raw fish, "
                "catch live fish), still (extract from plants, brew drink from plant, brew drink from fruit, make mead)"
                ) in text  # four tasks: all named, not three and "..."
        assert "carpenter (make wooden shield, make wooden buckler, make bed, ...)" in text  # repeats named once
        assert "vermin catcher's shop\n" in text and "trade depot" in text  # no tasks listed: the bare name
        assert "dig (tunnels)" in text and "labor" in text and "miners" not in text
        assert "make wooden bucket" not in text and "workshop tasks" in text
        assert overseer.index_text({"options": [], "index": []}) == []
    print("ok")


main()
