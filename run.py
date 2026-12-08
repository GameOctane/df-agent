#!/usr/bin/env python3
"""Measure how long a fort survives under a decider.

Usage: ./run.py DECIDER [--years N] [--fort NAME] [--normal-speed]
Writes runs/<time>-<decider>/log.jsonl and result.json.
"""
import argparse
import json
import subprocess
import time

import fort
import notebook
from rules import DECIDERS

YEAR = 403200  # ticks


def wait_for_fort():
    deadline = time.time() + 180
    while time.time() < deadline:
        time.sleep(5)
        try:
            out = fort.game("act.lua", "ready")
            if out["ok"]:
                return
        except (subprocess.CalledProcessError, ValueError):
            pass
    raise SystemExit("the fort did not load")


def capture(folder):
    """Record what is on screen, to find out what blocked the game."""
    (folder / "stuck.txt").write_text(fort.game("act.lua", "screen")["message"] + "\n")
    subprocess.run(["docker", "exec", "-e", "DISPLAY=:99", fort.NAME,
                    "import", "-window", "root", "/tmp/stuck.png"], check=False)
    subprocess.run(["docker", "cp", f"{fort.NAME}:/tmp/stuck.png", str(folder / "stuck.png")], check=False)


def when(s):
    return s["year"] * YEAR + s["tick"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decider", choices=DECIDERS)
    ap.add_argument("--years", type=float, default=1)
    ap.add_argument("--fort", default="egenber")
    ap.add_argument("--normal-speed", action="store_true", help="for watching; tests run uncapped")
    args = ap.parse_args()

    folder = fort.ROOT / "runs" / f"{time.strftime('%Y%m%d-%H%M%S')}-{args.decider}"
    folder.mkdir(parents=True)
    df_sh = str(fort.ROOT / "df.sh")
    fort.sh(df_sh, "start", args.fort)
    try:
        wait_for_fort()
        if not args.normal_speed:
            fort.act("fast")
        first = s = fort.snapshot()
        start, end, outcome, stuck = when(s), when(s) + int(args.years * YEAR), "survived", 0
        last_log = 0
        dry_ticks = 0
        hungry_ticks = 0
        decide = DECIDERS[args.decider]()
        with (folder / "log.jsonl").open("w") as log:
            while when(s) < end:
                actions = [(a, fort.act(*a)) for a in decide(s)]
                if s["paused"]:
                    fort.act("unpause")
                if actions or when(s) - last_log >= 8400:  # weekly, and on any action
                    last_log = when(s)
                    row = {k: s[k] for k in ("year", "tick", "population", "idle", "drink", "meals", "raw_food")}
                    row["threats"] = len(fort.as_list(s["threats"]))
                    row["dead"] = [[d["name"], d["cause"]] for d in fort.as_list(s["dead"])]
                    row["actions"] = [[*a, r["message"]] for a, r in actions]
                    log.write(json.dumps(row, ensure_ascii=False) + "\n")
                    log.flush()
                time.sleep(3)
                before = when(s)
                s = fort.snapshot(s["last_report"])
                # the game's own announcements, so a fort's story can be told later
                for event in fort.as_list(s["events"]):
                    if "cancels " not in event["text"]:
                        log.write(json.dumps({"year": event["year"], "tick": event["tick"], "event": event["text"]},
                                             ensure_ascii=False) + "\n")
                if s["drink"] == 0:
                    dry_ticks += when(s) - before
                if s["meals"] + s["raw_food"] == 0:
                    hungry_ticks += when(s) - before
                if s["population"] == 0:
                    outcome = "fort fell"
                    break
                stuck = stuck + 1 if when(s) == before else 0
                if stuck >= 2:
                    for text in fort.as_list(fort.act("popups").get("texts")):
                        log.write(json.dumps({"year": s["year"], "tick": s["tick"], "popup": text},
                                             ensure_ascii=False) + "\n")
                if stuck >= 20:
                    outcome = "stuck (game stopped advancing)"
                    capture(folder)
                    break
        result = {
            "decider": args.decider, "fort": args.fort, "outcome": outcome,
            "days_survived": (when(s) - start) // 1200, "days_without_drink": dry_ticks // 1200,
            "days_without_food": hungry_ticks // 1200, "unhappy_end": s["unhappy"], "complaints": dict(s["complaints"] or {}),
            "population_start": first["population"], "population_end": s["population"],
            "deaths": len(fort.as_list(s["dead"])),
            "drink_end": s["drink"], "food_end": s["meals"] + s["raw_food"],
        }
        (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
        print(json.dumps(result))
        if args.decider == "learner" and not outcome.startswith("stuck"):
            book = notebook.load()
            causes = [d["cause"] for d in fort.as_list(s["dead"])]
            for lesson in notebook.learn(book, causes, result["days_survived"], result["days_without_drink"],
                                         result["days_without_food"], result["unhappy_end"], result["complaints"]):
                print("Learned:", lesson["text"])
            notebook.save(book)
    finally:
        # The game's own log says things like who starved; keep it before the container goes.
        subprocess.run(["docker", "cp", f"{fort.NAME}:/opt/df/gamelog.txt", str(folder / "gamelog.txt")], check=False)
        fort.sh(df_sh, "stop")


if __name__ == "__main__":
    main()
