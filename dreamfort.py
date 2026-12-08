#!/usr/bin/env python3
"""Build DFHack's Dreamfort in stages, moving on when the dwarves finish. Experimental.

Usage: DF_NAME=<lab container> ./dreamfort.py [MINUTES]
Uses a running Egenber game. The site was measured on that map (docs/plan.md).
"""
import re
import subprocess
import sys
import time

import fort
import rules
import run

# (blueprint, z, what has to run out before the next stage)
STAGES = [("surface1", 164, "dig"), ("surface2", 164, "dig"), ("farming1", 163, "dig"),
          # the soil above gives no stone, so dig the industry level in rock before furnishing
          ("central_stairs", 162, "dig"), ("industry1", 161, "dig"), ("farming2", 163, "unbuilt"),
          ("industry2", 161, "unbuilt"),
          # services (dining hall, hospital) is four levels deep, below industry
          ("central_stairs", 160, "dig"), ("services1", 159, "dig"), ("services2", 159, "unbuilt")]
CENTRE = "24,165"


def cmd(*args):
    out = subprocess.run(["docker", "exec", fort.NAME, "/opt/df/dfhack-run", *args], capture_output=True, timeout=120)
    text = re.sub(r"\x1b\[[0-9;]*m", "", (out.stdout + out.stderr).decode("utf-8", "replace"))
    return "\n".join(line for line in text.splitlines() if "locale" not in line)


def main():
    minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 30
    run.wait_for_fort()
    fort.act("manager")
    for tool in ("suspendmanager", "prioritize", "autochop", "seedwatch", "orders-sort"):
        cmd("enable", tool)
    print(cmd("quickfort", "orders", "library/dreamfort.csv", "-n", "/surface2, /farming2, /industry2, /services2")[-600:])
    fort.act("fast")
    decide = rules.basic(("drink", "food"))
    stage, applied, deadline, last_report, history = 0, False, time.time() + minutes * 60, 0, []
    while time.time() < deadline and stage < len(STAGES):
        name, z, waits_for = STAGES[stage]
        s = fort.snapshot()
        if not applied:
            out = cmd("quickfort", "run", "library/dreamfort.csv", "-n", f"/{name}", "-c", f"{CENTRE},{z}")
            print(f"== applied {name} (tick {s['tick']})\n{out[-700:]}", flush=True)
            applied, history = True, []
        for action in decide(s):
            if action[0] != "farm":  # Dreamfort brings its own farms
                fort.act(*action)
        fort.act("popups")
        fort.act("unpause")
        time.sleep(15)
        left = fort.game("progress.lua")
        history.append(left[waits_for])
        if time.time() - last_report > 60:
            last_report = time.time()
            print(f"{name}: tick {s['tick']} year {s['year']} pop {s['population']} dead {len(fort.as_list(s['dead']))} {left}", flush=True)
        done = left[waits_for] == 0
        stalled = len(history) > 32 and min(history[-32:]) >= min(history[:-32])  # eight minutes without progress
        if done or stalled:
            print(f"== {name} {'finished' if done else 'STALLED'} with {left}", flush=True)
            stage, applied = stage + 1, False
    fort.act("pause")
    print("stages done:", stage, "of", len(STAGES), fort.game("progress.lua"))


if __name__ == "__main__":
    main()
