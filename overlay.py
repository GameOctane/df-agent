#!/usr/bin/env python3
"""The overseer's 720p picture: the fort, what it is thinking, its rulebook and the fallen.

Usage: DF_NAME=df-lab ./overlay.py SECONDS OUT.mp4     record a test file
       DF_NAME=df-lab ./overlay.py --live              BROADCAST to Twitch until stopped
Music from music/ is mixed in. The key is read from ~/.config/twitch-stream/env. It only reads the fort and moves the camera, so it can run
beside overseer.py.
"""
import json
import pathlib
import random
import re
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


def today(s):
    """Days since this fort began, by the game's own clock."""
    saved = HOME / "checkpoint" / "resume.json"
    if not saved.exists():  # nothing saved before the first turn ends
        return 0
    return (s["year"] * 403200 + s["tick"] - json.loads(saved.read_text())["start"]) // 1200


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
    put("top", f"FORT {number}    Day {today(s)}    Dwarves {s['population']}    Drink {s['drink']}    "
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


def playlist():
    """A shuffled list of the music for ffmpeg."""
    tracks = list((fort.ROOT / "music").glob("*.mp3"))
    if not tracks:
        raise SystemExit("no music in music/")
    random.shuffle(tracks)
    path = fort.ROOT / "runs" / "video" / "playlist.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join("file '%s'\n" % str(t).replace("'", "'\\''") for t in tracks))
    return str(path)


def twitch_url():
    env = (pathlib.Path.home() / ".config" / "twitch-stream" / "env").read_text()
    found = re.search(r"""^(?:export )?TWITCH_KEY=["']?([A-Za-z0-9_]+)""", env, re.M)
    if not found:
        raise SystemExit("no TWITCH_KEY in ~/.config/twitch-stream/env")
    return f"rtmp://live.twitch.tv/app/{found[1]}"


def main():
    live = sys.argv[1:] == ["--live"]
    if live:
        target = ["-f", "flv", twitch_url()]
    else:
        seconds, out = int(sys.argv[1]), pathlib.Path(sys.argv[2])
        out.parent.mkdir(parents=True, exist_ok=True)
        target = ["-t", str(seconds), "-f", "mp4", str(out)]
    number = json.loads((HOME / "notebook.json").read_text())["forts"] if (HOME / "notebook.json").exists() else 1
    update(number)
    # The game's container has no network: it makes the picture, and this machine adds sound and sends it.
    picture = subprocess.Popen(["docker", "exec", fort.NAME, "ffmpeg", "-hide_banner", "-loglevel", "error",
                                "-f", "x11grab", "-draw_mouse", "0", "-framerate", "15",
                                "-video_size", "1600x1200", "-i", ":99", "-vf", filters(), "-r", "30",
                                "-c:v", "libx264", "-preset", "veryfast", "-b:v", "2500k", "-maxrate", "2500k",
                                "-bufsize", "5000k", "-g", "60", "-keyint_min", "60", "-sc_threshold", "0",
                                "-pix_fmt", "yuv420p", "-f", "mpegts", "-"], stdout=subprocess.PIPE)
    sender = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                               "-thread_queue_size", "1024", "-i", "-",
                               "-re", "-stream_loop", "-1", "-f", "concat", "-safe", "0", "-i", playlist(),
                               "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
                               "-ar", "44100", "-ac", "2", *target], stdin=picture.stdout)
    picture.stdout.close()
    try:
        while sender.poll() is None:
            time.sleep(5)
            try:
                update(number)
            except (subprocess.SubprocessError, ValueError):
                pass  # the game is busy saving or loading
    finally:
        picture.kill()
        sender.terminate()
        sender.wait()
        # killing "docker exec" does not stop the ffmpeg inside the container
        subprocess.run(["docker", "exec", fort.NAME, "pkill", "-f", "x11grab"], check=False, capture_output=True)
    if not live and not out.exists():
        raise SystemExit("recording failed")


if __name__ == "__main__":
    main()
