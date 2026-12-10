#!/usr/bin/env python3
"""Write the viewers' panel data from the overseer's records and the running game.

Usage: DF_NAME=df-lab ./extension/export.py        writes runs/panel.json
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fort  # noqa: E402
import rulebook  # noqa: E402
from overlay import deaths_in, fort_number, log_rows  # noqa: E402

OUT = fort.ROOT / "runs" / "panel.json"


def build():
    rows, book, number = log_rows(), rulebook.load(), fort_number()
    past = [{"number": f["fort"], "days": f["days"], "dead": f["deaths"]} for f in book["forts"][-30:]]
    steps = [rulebook.describe(a) for a in book["procedure"]]
    rules = [f"when {r['stat']} is {r['is']} {r['number']}: {rulebook.describe(r['do'])}" for r in book["rules"]]
    thoughts = [r["thought"] for r in rows if r.get("thought")]
    moves = [r for r in rows if "action" in r]
    now = {"fort": number, "playing": False, "day": max((r["day"] for r in rows if "day" in r), default=0),
           "version": book["version"], "thought": (thoughts or [""])[-1], "dwarves": [],
           "alive": None, "drink": None, "food": None,
           "news": [f"Day {m['day']}: {m['action']}" + ("" if m.get("ok", True) else " (refused)")
                     for m in moves[-6:]][::-1],
           "fallen": [{"name": name.split(' "')[0], "cause": cause, "day": day}
                      for name, cause, day in deaths_in(rows)]}
    try:
        snap = fort.snapshot()
        if snap["population"]:
            now.update(playing=True, alive=snap["population"], drink=snap["drink"],
                       food=snap["meals"] + snap["raw_food"], dwarves=fort.as_list(fort.game("roster.lua")["dwarves"]))
    except Exception:  # between forts there is no game to ask
        pass
    # "lessons" is the rulebook: the relay insists on these three names
    return {"now": now, "forts": past, "lessons": {"steps": steps[:200], "rules": rules[:100]}}


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(build(), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
