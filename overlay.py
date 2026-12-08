#!/usr/bin/env python3
"""The overseer's 720p picture: the fort, what it is thinking, its rulebook and the fallen.

Usage: DF_NAME=df-lab ./overlay.py SECONDS OUT.mp4
Records a file; it does not go live. It only reads the fort and moves the camera, so it can run
beside overseer.py.
"""
import json
import pathlib
import subprocess
import sys
import textwrap
import time

import fort
import rulebook
from video import FONT, plain, put

HOME = fort.ROOT / "runs" / "overseer"
WIDTH = 34  # characters across the side panel


def log_rows():
    folders = sorted(HOME.glob("2*/log.jsonl"))
    if not folders:
        return []
    return [json.loads(line) for line in folders[-1].read_text().splitlines() if line.endswith("}")]


def wrap(text, lines):
    out = textwrap.wrap(plain(text), WIDTH)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][:WIDTH - 3] + "..."
    return out


def panel(rows, book, dead):
    """The side panel as text."""
    moves = [r for r in rows if "action" in r]
    thought = next((r for r in reversed(rows) if "thought" in r), None)
    out = ["WHAT IT DID"]
    if moves:
        last = moves[-1]
        out += wrap(last["action"], 3)
        why = {"procedure": "(from its own procedure)", "rule": f"(its rule: {last['why']})"}
        out += wrap(why.get(last["who"], f'"{last["why"]}"'), 6)
    else:
        out.append("Thinking about its first move...")
    out += ["", f"ITS RULEBOOK  v{book['version']}"]
    if not book["procedure"] and not book["rules"]:
        out.append("Empty. Nothing has gone wrong yet.")
    for number, action in enumerate(book["procedure"][:6], 1):
        out += wrap(f"{number}. {rulebook.describe(action)}", 1)
    for rule in book["rules"][:4]:
        out += wrap(f"if {rule['stat']} {rule['is']} {rule['number']}: {rulebook.describe(rule['do'])}", 1)
    if thought and thought["thought"]:
        out += [""] + wrap(thought["thought"], 4)
    out += ["", f"THE FALLEN  {len(dead)}"]
    out += [wrap(f"{d['name'].split(',')[0]} - {d['cause'].lower()}", 1)[0] for d in dead[-4:]] or ["Nobody yet."]
    return "\n".join(out)


def update(number):
    s = fort.snapshot()
    rows = log_rows()
    changed = [r for r in rows if "changed" in r]
    start = f"Day {changed[-1]['day']}" if changed else "Day 0"
    put("top", f"FORT {number}    {start}    Dwarves {s['population']}    Drink {s['drink']}    "
               f"Food {s['meals'] + s['raw_food']}")
    put("side", panel(rows, rulebook.load(), fort.as_list(s["dead"])))
    news = changed[-1]["news"] if changed else []
    put("ticker", plain(news[-1] if news else " ")[:90] or " ")
    fort.sh("docker", "exec", fort.NAME, "/opt/df/dfhack-run", "lua", "-f", "/opt/df/agent/camera.lua")


def filters():
    text = f"fontfile={FONT}:reload=1:expansion=none:fontcolor=0xf0e2c0"
    return ("crop=440:310:580:445,scale=880:620:flags=neighbor,pad=1280:720:0:50:color=0x120c08"
            f",drawtext={text}:textfile=/tmp/top:fontsize=24:x=20:y=13"
            f",drawtext={text}:textfile=/tmp/side:fontsize=17:line_spacing=5:x=896:y=62"
            f",drawtext={text}:textfile=/tmp/ticker:fontsize=18:x=20:y=686")


def main():
    seconds, out = int(sys.argv[1]), pathlib.Path(sys.argv[2])
    number = json.loads((HOME / "notebook.json").read_text())["forts"] if (HOME / "notebook.json").exists() else 1
    update(number)
    ffmpeg = subprocess.Popen(["docker", "exec", fort.NAME, "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                               "-benchmark", "-f", "x11grab", "-draw_mouse", "0", "-framerate", "15",
                               "-video_size", "1600x1200", "-i", ":99", "-t", str(seconds), "-vf", filters(),
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                               "/tmp/clip.mp4"])
    while ffmpeg.poll() is None:
        time.sleep(5)
        update(number)
    if ffmpeg.returncode:
        raise SystemExit("ffmpeg failed")
    out.parent.mkdir(parents=True, exist_ok=True)
    fort.sh("docker", "cp", f"{fort.NAME}:/tmp/clip.mp4", str(out))


if __name__ == "__main__":
    main()
