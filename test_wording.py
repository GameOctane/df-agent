#!/usr/bin/env python3
"""Offline checks for the Farms line and the barrel count in the prompt. No game, no model.

Usage: ./test_wording.py [LOOK.json]   a look made by `overseer.lua look` (optional, rendered and checked)
The wording itself is made in scripts/overseer.lua and scripts/situation.lua; this checks that the prompt
carries those lines unchanged and that the invented 'this season' wording is gone.
"""
import json
import pathlib
import sys

import overseer

ROOT = pathlib.Path(__file__).parent
FARMS = ["farm plot outdoors: no seed in stock grows here",
         "farm plot outdoors: planting barley (3 of 9 tiles have a plant)",
         "farm plot underground: planting plump helmets (0 of 3 tiles have a plant)"]
GOODS = "All loose goods: drinks 45, barrels 15 (3 empty), fish 15. Forbidden: 0. Rotten: 0."


def render(look):
    snap = {"population": 9, "idle": 0, "dead": [], "unhappy": 0, "threats": [], "jobs": {}}
    seen = {"buildings": {}, "rooms": [], "map": "", "counts": {}, "cancelled": "", "thirsty": 0, "hungry": 0,
            "named": {}, "stocks": {k: 0 for k in ("drink", "meals", "raw food")}, **look}
    return overseer.prompt_for(seen, snap, [], [], 1, listed=["do nothing and wait"]).split("\n")


lines = render({"farms": FARMS, "situation": [GOODS]})
assert "Farms: " + "; ".join(FARMS) in lines
assert GOODS in lines
assert "Farms: none" in render({"farms": [], "situation": []})

farm_code = (ROOT / "scripts/overseer.lua").read_text()
assert "this season" not in farm_code and "nothing can be planted" not in farm_code
assert "no seed in stock grows here" in farm_code and "tiles have a plant" in farm_code
assert "' (%d empty)'" in (ROOT / "scripts/situation.lua").read_text()

if len(sys.argv) > 1:  # a real look from a game
    o = open(sys.argv[1]).read()
    for l in render(json.loads(o[o.index("{"):o.rindex("}") + 1])):
        if l.startswith(("Farms:", "All loose goods")):
            print(l)
print("all checks passed")
