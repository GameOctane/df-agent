#!/usr/bin/env python3
"""Record the fort with camera and overlay. Writes a file; it does not go live.

Usage: DF_NAME=<container> ./video.py SECONDS OUT.mp4
"""
import json
import re
import subprocess
import sys
import time

import fort
import notebook
import ticker

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"


def put(name, text):
    subprocess.run(["docker", "exec", "-i", fort.NAME, "sh", "-c", f"cat > /tmp/{name}.new && mv /tmp/{name}.new /tmp/{name}"],
                   input=text.encode(), check=True)


def row(s):
    out = {k: s[k] for k in ("year", "tick", "population", "idle", "drink", "meals", "raw_food")}
    out["threats"] = len(fort.as_list(s["threats"]))
    out["dead"] = [[d["name"], d["cause"]] for d in fort.as_list(s["dead"])]
    return out


def plain(text):
    return re.sub(r"[^\x20-\x7eÀ-ɏ]", "", text).strip()  # the font has no emoji


def fit(lines, width=88):
    """Newest first, whole items only, never wider than the screen."""
    shown = []
    for line in reversed([plain(line) for line in lines]):
        line = re.sub(r' "[^"]*"', "", line)  # drop translated surnames
        if len(line) > width:
            line = line[:width - 3].rstrip() + "..."
        if shown and len("   |   ".join(shown + [line])) > width:
            break
        shown.append(line)
    return "   |   ".join(shown)


def update(rows):
    s = fort.snapshot()
    rows.append(row(s))
    season = ticker.SEASONS[min(s["tick"] // 100800, 3)]
    put("top", f"EGENBER   {season}, year {s['year']}     Dwarves {s['population']}   "
               f"Dead {len(fort.as_list(s['dead']))}   Drink {s['drink']}   Food {s['meals'] + s['raw_food']}")
    put("ticker", fit(ticker.lines(rows)))
    out = subprocess.run(["docker", "exec", fort.NAME, "/opt/df/dfhack-run", "lua", "-f", "/opt/df/agent/camera.lua"],
                         capture_output=True, check=True).stdout.decode("utf-8", "replace")
    caption = plain(re.sub(r"\x1b\[[0-9;]*m", "", out))
    put("caption", caption[:70] or " ")
    out = subprocess.run(["docker", "exec", fort.NAME, "/opt/df/dfhack-run", "lua", "-f", "/opt/df/agent/legend.lua"],
                         capture_output=True, check=True).stdout.decode("utf-8", "replace")
    lines = [line for line in re.sub(r"\x1b\[[0-9;]*m", "", out).splitlines() if line.strip()]
    put("legend", "\n".join(line[:34] for line in lines) or " ")


def filters(lesson):
    text = f"fontfile={FONT}:reload=1:expansion=none:fontcolor=0xf0e2c0"
    card = (f",drawbox=x=1200:y=760:w=690:h=200:color=0xe6d3a3@0.96:t=fill:enable='between(t,4,20)'"
            f",drawtext=fontfile={FONT}:textfile=/tmp/card:expansion=none:fontcolor=0x3a2410:fontsize=28:"
            f"line_spacing=10:x=1226:y=788:enable='between(t,4,20)'") if lesson else ""
    return ("crop=640:360:480:420,scale=1920:1080:flags=neighbor"
            ",drawbox=x=0:y=0:w=iw:h=70:color=0x120c08@0.92:t=fill"
            f",drawtext={text}:textfile=/tmp/top:fontsize=32:x=28:y=18"
            ",drawbox=x=0:y=ih-70:w=iw:h=70:color=0x120c08@0.92:t=fill"
            f",drawtext={text}:textfile=/tmp/ticker:fontsize=30:x=28:y=h-50"
            f",drawtext={text}:textfile=/tmp/caption:fontsize=26:x=28:y=88:box=1:boxcolor=0x120c08@0.85:boxborderw=10"
            f",drawtext={text}:textfile=/tmp/legend:fontsize=24:line_spacing=8:x=w-tw-28:y=96:box=1:boxcolor=0x120c08@0.85:boxborderw=14" + card)


def wrap(words, width=40):
    lines = [""]
    for word in words.split():
        if len(lines[-1]) + len(word) >= width:
            lines.append("")
        lines[-1] = (lines[-1] + " " + word).strip()
    return "\n".join(lines)


def main():
    seconds, out = int(sys.argv[1]), sys.argv[2]
    lessons = notebook.load()["lessons"]
    if lessons:
        put("card", f"LESSON {len(lessons)}\n" + wrap(lessons[-1]["text"]))
    rows = []
    update(rows)
    time.sleep(2)
    ffmpeg = subprocess.Popen(["docker", "exec", fort.NAME, "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                               "-f", "x11grab", "-draw_mouse", "0", "-framerate", "30", "-video_size", "1600x1200",
                               "-i", ":99", "-t", str(seconds), "-vf", filters(lessons), "-c:v", "libx264",
                               "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "/tmp/clip.mp4"])
    while ffmpeg.poll() is None:
        time.sleep(5)
        fort.act("popups")
        fort.act("unpause")
        update(rows)
    if ffmpeg.returncode:
        raise SystemExit("ffmpeg failed")
    subprocess.run(["docker", "cp", f"{fort.NAME}:/tmp/clip.mp4", out], check=True)


if __name__ == "__main__":
    main()
