#!/usr/bin/env python3
"""Usage: ./fort.py summary
       ./fort.py watch [seconds between readings]
       ./fort.py do pause | unpause | brew N | barrel N | cook N | farm | gates
       ./fort.py do gate "NAME" raised|lowered
       ./fort.py do blueprint NAME X Y Z [dry]"""
import json
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
NAME = os.environ.get("DF_NAME", "df-agent")
SEASONS = ["spring", "summer", "autumn", "winter"]


def sh(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=60).stdout


def game(script, *args):
    """Run one of our scripts inside the game and return the JSON it prints."""
    out = sh(str(ROOT / "df.sh"), "run", "lua", "-f", f"/opt/df/agent/{script}", *map(str, args))
    out = re.sub(r"\x1b\[[0-9;]*m", "", out)  # strip terminal colour codes
    return json.loads(out[out.index("{"):out.rindex("}") + 1])


def jobs(snap):
    """What the dwarves are doing, the commonest first: ["Dig 3", ...]."""
    doing = snap.get("jobs") or {}
    return [f"{what} x{n}" for what, n in sorted(doing.items(), key=lambda j: (j[0] == "No job", -j[1], j[0]))]


def snapshot(since=-1):
    return game("snapshot.lua", since)


def act(verb, *args):
    result = game("act.lua", verb, *args)
    if verb == "unpause":
        # The first unpause after loading a save gets cancelled, so check once.
        time.sleep(1)
        if snapshot()["paused"]:
            result = game("act.lua", verb)
    return result


def as_list(value):  # DFHack encodes an empty list as {}
    return value or []


def summary(s):
    threats = as_list(s["threats"])
    lines = [
        f"Year {s['year']}, {SEASONS[s['tick'] // 100800]}",
        f"Population {s['population']:>4}   Idle     {s['idle']:>5}",
        f"Drink      {s['drink']:>4}   Meals    {s['meals']:>5}   Raw food {s['raw_food']:>5}",
        f"Threats    {len(threats):>4}   Deaths   {len(as_list(s['dead'])):>5}",
    ]
    lines += [f"  ! {t}" for t in threats[:5]]
    return "\n".join(lines)


def watch(interval):
    """Append everything that happens to runs/<container id>/events.jsonl."""
    run = sh("docker", "inspect", "-f", "{{.Id}}", NAME)[:12]
    folder = ROOT / "runs" / run
    folder.mkdir(parents=True, exist_ok=True)
    log, state = folder / "events.jsonl", folder / "state.json"
    seen = json.loads(state.read_text()) if state.exists() else None
    print(f"Logging to {log}  (Ctrl-C to stop)")
    while True:
        s = snapshot(seen["last_report"] if seen else -1)
        dead = as_list(s["dead"])
        new = []
        if seen is None:  # first reading: record where we started, not old history
            new.append({"type": "start", "year": s["year"], "tick": s["tick"],
                        "population": s["population"], "earlier_deaths": len(dead)})
        else:
            new += [{"type": "announcement", **e} for e in as_list(s["events"])]
            new += [{"type": "death", "year": s["year"], "tick": s["tick"], **d}
                    for d in dead if d["id"] not in seen["dead"]]
        with log.open("a") as f:
            for event in new:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
        seen = {"last_report": s["last_report"], "dead": [d["id"] for d in dead]}
        state.write_text(json.dumps(seen))
        time.sleep(interval)


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "summary":
        print(summary(snapshot()))
    elif command == "do" and len(sys.argv) > 2:
        result = act(*sys.argv[2:])
        print(result["message"])
        for gate in result.get("gates", []):
            print(f"  {gate['name']:<20} {gate['state']}")
        sys.exit(0 if result["ok"] else 1)
    elif command == "watch":
        try:
            watch(float(sys.argv[2]) if len(sys.argv) > 2 else 5)
        except KeyboardInterrupt:
            pass
    else:
        sys.exit(__doc__)
