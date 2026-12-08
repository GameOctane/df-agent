#!/usr/bin/env python3
"""The overseer's 720p picture: the fort, what it is thinking, its rulebook and the fallen.

Usage: DF_NAME=df-lab ./overlay.py SECONDS OUT.mp4     record a test file
       DF_NAME=df-lab ./overlay.py --live              BROADCAST to Twitch until stopped
Music from music/ and the overseer's voice (voice.py) are mixed in. The key is read from ~/.config/twitch-stream/env. It only reads the fort and moves the camera, so it can run
beside overseer.py.
"""
import io
import itertools
import json
import pathlib
import random
import re
import subprocess
import sys
import threading
import time

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

import fort
import rulebook
import voice
from video import plain

HOME = fort.ROOT / "runs" / "overseer"
FONTS = "/usr/share/fonts/truetype/dejavu/DejaVuSerif"
INK, RED, FADED = (52, 33, 16), (128, 30, 18), (112, 84, 50)
GOLD, GOLD_DARK, CREAM, WOOD = (214, 170, 82), (122, 88, 38), (244, 230, 196), (28, 18, 11)
PANEL = (880, 56, 1272, 664)  # left, top, right, bottom of the parchment
GAME = (8, 56, 864, 608)      # left, top, width, height of the fort picture
KEY_TOP = 506                 # the symbol key fills the panel below this
TILE = (9, 13)                # pixels of one map tile in the game window
ORIGIN = (3, 2)               # the game centres its grid in the 1600x1200 window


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


def font(size, bold=False):
    return ImageFont.truetype(f"{FONTS}{'-Bold' if bold else ''}.ttf", size)


def wrap(text, face, width, lines):
    """Break text to fit a width in pixels, ending with ... if it does not all fit."""
    out, line = [], ""
    for word in plain(text).split():
        trial = f"{line} {word}".strip()
        if face.getlength(trial) > width and line:
            out.append(line)
            line = word
        else:
            line = trial
    out += [line] if line else []
    if len(out) > lines:
        out = out[:lines]
        while face.getlength(out[-1] + "...") > width:
            out[-1] = out[-1][:-1]
        out[-1] = out[-1].rstrip(" .,") + "..."
    return out


def parchment(size):
    paper = Image.open(fort.ROOT / "chronicle" / "art" / "parchment.jpg").convert("RGB")
    return ImageEnhance.Brightness(paper.resize(size)).enhance(1.08)


def side(draw, rows, book, dead):
    """The side panel: what it did, its rulebook, the fallen."""
    left, y, width = PANEL[0] + 22, PANEL[1] + 14, PANEL[2] - PANEL[0] - 44

    def heading(text):
        nonlocal y
        draw.text((left, y), text, font=font(17, True), fill=RED)
        y += 24
        draw.line((left, y, left + width, y), fill=GOLD_DARK, width=2)
        y += 8

    def say(text, size=16, lines=1, colour=INK, bold=False):
        nonlocal y
        face = font(size, bold)
        for line in wrap(text, face, width, lines):
            if y + size + 4 > KEY_TOP - 6:
                return
            draw.text((left, y), line, font=face, fill=colour)
            y += size + 6

    moves = [r for r in rows if "action" in r]
    heading("THE OVERSEER")
    if moves:
        last = moves[-1]
        say(last["action"][:1].upper() + last["action"][1:], 17, 3, bold=True)
        why = {"procedure": "From its own procedure.", "rule": f"Its own rule: {last['why']}."}
        say(why.get(last["who"], f'"{last["why"]}"'), 15, 6, FADED)
    else:
        say("Thinking about its first move...", 16, 2, FADED)
    y += 10
    heading(f"ITS RULEBOOK  \u00b7  version {book['version']}")
    if not book["procedure"] and not book["rules"]:
        say("Blank. Nothing has gone wrong yet.", 15, 2, FADED)
    steps = [(action, len(list(same))) for action, same in itertools.groupby(book["procedure"])]
    for number, (action, times) in enumerate(steps[:5], 1):
        say(f"{number}. {rulebook.describe(action)}" + (f"  \u00d7{times}" if times > 1 else ""), 15)
    if len(steps) > 5:
        say(f"...and {len(steps) - 5} more steps", 13, 1, FADED)
    for rule in book["rules"][:3]:
        say(f"\u2022 if {rule['stat']} {rule['is']} {rule['number']}: {rulebook.describe(rule['do'])}", 15)
    y += 10
    heading(f"THE FALLEN  \u00b7  {len(dead)}")
    for d in dead[-2:]:
        say(f"\u2020 {d['name'].split(',')[0]}, {d['cause'].lower()}", 15)
    if not dead:
        say("Nobody. Yet.", 15, 1, FADED)


# the game's sixteen colours
PALETTE = [(0, 0, 0), (32, 112, 220), (0, 170, 60), (0, 170, 170), (190, 30, 40), (150, 60, 190),
           (200, 150, 40), (190, 190, 190), (120, 120, 120), (90, 150, 255), (20, 250, 100),
           (30, 250, 230), (250, 40, 70), (200, 110, 250), (255, 230, 40), (255, 255, 255)]


def creature_icon(symbol, colour):
    """An 18x26 picture of a creature: its letter in its colour, or a smiling face for a dwarf."""
    icon = Image.new("RGB", (18, 26), (0, 0, 0))
    draw = ImageDraw.Draw(icon)
    shade = PALETTE[colour % 16]
    if symbol == "smiley":
        draw.ellipse((1, 5, 16, 20), fill=shade)
        draw.rectangle((5, 9, 6, 11), fill=(0, 0, 0))
        draw.rectangle((11, 9, 12, 11), fill=(0, 0, 0))
        draw.arc((4, 8, 13, 17), 25, 155, fill=(0, 0, 0), width=2)
    else:
        draw.text((9, 13), symbol, font=font(20, True), fill=shade, anchor="mm")
    return icon


def symbols():
    """One example of each thing in view: [(picture, name)].

    Things that stay put are cut from the game's own screen; creatures are drawn."""
    out = fort.sh("docker", "exec", fort.NAME, "/opt/df/dfhack-run", "lua", "-f", "/opt/df/agent/key.lua")
    shot = subprocess.run(["docker", "exec", "-e", "DISPLAY=:99", fort.NAME, "import", "-window", "root", "png:-"],
                          capture_output=True, check=True, timeout=30).stdout
    screen = Image.open(io.BytesIO(shot)).convert("RGB")
    found = []
    for line in re.sub(r"\x1b\[[0-9;]*m", "", out).splitlines():
        match = re.match(r"(\d+) (\d+) (.+)", line.strip())
        if match:
            name, _, extra = match[3].partition("|")
            if extra:
                symbol, colour = extra.rsplit(" ", 1)
                found.append((creature_icon(symbol, int(colour)), name))
                continue
            x, y = ORIGIN[0] + int(match[1]) * TILE[0], ORIGIN[1] + int(match[2]) * TILE[1]
            icon = screen.crop((x, y, x + TILE[0], y + TILE[1])).resize((18, 26), Image.NEAREST)
            found.append((icon, name))
    return found


def draw_key(image, draw, found):
    left, width = PANEL[0] + 22, PANEL[2] - PANEL[0] - 44
    draw.text((left, KEY_TOP), "ON SCREEN", font=font(15, True), fill=RED)
    draw.line((left, KEY_TOP + 20, left + width, KEY_TOP + 20), fill=GOLD_DARK, width=2)
    for index, (icon, name) in enumerate(found[:10]):
        x, y = left + (index % 2) * (width // 2), KEY_TOP + 27 + (index // 2) * 26
        draw.rectangle((x, y, x + 21, y + 23), fill=(0, 0, 0))
        image.paste(icon.resize((16, 23), Image.NEAREST), (x + 3, y))
        for text in wrap(name, font(14), width // 2 - 34, 1):
            draw.text((x + 29, y + 3), text, font=font(14), fill=INK)


def skin(number, day, s, rows, book, caption, found=()):
    """Everything around the fort picture, as one 720p image."""
    image = Image.new("RGB", (1280, 720), WOOD)
    draw = ImageDraw.Draw(image)
    draw.text((16, 10), f"FORT {number}", font=font(26, True), fill=GOLD)
    draw.text((150, 18), f"Day {day}", font=font(18), fill=CREAM)
    x = 330
    for label, value in (("DWARVES", s["population"]), ("DRINK", s["drink"]),
                         ("FOOD", s["meals"] + s["raw_food"]), ("DEAD", len(fort.as_list(s["dead"])))):
        low = label in ("DRINK", "FOOD") and value < 3 * max(s["population"], 1)
        draw.rounded_rectangle((x, 8, x + 150, 46), 8, fill=(112, 28, 18) if low else (56, 38, 22),
                               outline=GOLD_DARK, width=2)
        draw.text((x + 12, 19), label, font=font(13, True), fill=GOLD)
        draw.text((x + 138, 27), str(value), font=font(22, True), fill=CREAM, anchor="rm")
        x += 164
    draw.text((1264, 27), "Learns By Failing", font=font(16), fill=GOLD, anchor="rm")
    left, top, width, height = GAME
    draw.rectangle((left - 5, top - 5, left + width + 4, top + height + 4), outline=GOLD_DARK, width=3)
    draw.rectangle((left - 2, top - 2, left + width + 1, top + height + 1), outline=GOLD, width=2)
    image.paste(parchment((PANEL[2] - PANEL[0], PANEL[3] - PANEL[1])), PANEL[:2])
    draw.rectangle(PANEL, outline=GOLD, width=2)
    side(draw, rows, book, fort.as_list(s["dead"]))
    draw_key(image, draw, found)
    changed = [r for r in rows if "changed" in r]
    news = changed[-1]["news"] if changed else []
    for line, y, face, colour in ((caption, 672, font(18, True), CREAM), (news[-1] if news else "", 697, font(14), GOLD)):
        for text in wrap(line, face, 860, 1):
            draw.text((12, y), text, font=face, fill=colour)
    draw.text((1272, 700), "Music: Alexander Nakarada, CC BY 4.0  |  Parchment: Caleb Kimbrough, CC BY 2.0",
              font=font(10), fill=FADED, anchor="rm")
    return image


frame = [b""]  # the surround as it should look now, sent to ffmpeg several times a second
IMAGE_RATE = 4


def send_images(pipe):
    """Push the current surround in real time, so it never drifts behind the fort picture."""
    due = time.monotonic()
    try:
        while True:
            pipe.write(frame[0])
            pipe.flush()
            due += 1 / IMAGE_RATE
            time.sleep(max(due - time.monotonic(), 0))
    except (BrokenPipeError, ValueError):
        pass  # the picture has stopped


def put_image(surround, subtitle=""):
    left, top, width, height = GAME
    image = surround.convert("RGBA")
    image.paste((0, 0, 0, 0), (left, top, left + width, top + height))  # the window onto the fort
    if subtitle:
        draw, face = ImageDraw.Draw(image), font(22, True)
        text = wrap(subtitle, face, width - 80, 6)
        y = top + height - 16 - 30 * len(text)
        draw.rounded_rectangle((left + 20, y - 10, left + width - 20, top + height - 8), 12, fill=(16, 10, 6, 220))
        for line in text:
            draw.text((left + width // 2, y), line, font=face, fill=CREAM, anchor="ma")
            y += 30
    data = io.BytesIO()
    image.save(data, "PNG", compress_level=1)
    frame[0] = data.getvalue()


def update(number):
    s = fort.snapshot()
    out = fort.sh("docker", "exec", fort.NAME, "/opt/df/dfhack-run", "lua", "-f", "/opt/df/agent/camera.lua")
    caption = plain(re.sub(r"\x1b\[[0-9;]*m", "", out))
    time.sleep(0.5)  # let the game redraw after the camera moves
    return skin(number, today(s), s, log_rows(), rulebook.load(), caption, symbols())


def filters():
    left, top, width, height = GAME
    return (f"[0:v]crop={width // 2}:{height // 2}:{800 - width // 4}:{600 - height // 4},"
            f"scale={width}:{height}:flags=neighbor,pad=1280:720:{left}:{top}[fort];"
            "[fort][1:v]overlay=0:0,format=yuv420p")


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
    surround = update(number)
    put_image(surround)
    # The game's container has no network: it makes the picture, and this machine adds sound and sends it.
    picture = subprocess.Popen(["docker", "exec", "-i", fort.NAME, "ffmpeg", "-hide_banner", "-loglevel", "error",
                                "-thread_queue_size", "256", "-f", "x11grab", "-draw_mouse", "0", "-framerate", "30",
                                "-video_size", "1600x1200", "-i", ":99",
                                "-thread_queue_size", "4", "-probesize", "32", "-analyzeduration", "0",
                                "-f", "image2pipe", "-framerate", str(IMAGE_RATE), "-c:v", "png", "-i", "-",
                                "-filter_complex", filters(), "-r", "30",
                                "-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-b:v", "2500k", "-maxrate", "2500k",
                                "-bufsize", "5000k", "-g", "60", "-keyint_min", "60", "-sc_threshold", "0",
                                "-pix_fmt", "yuv420p", "-f", "mpegts", "-"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    threading.Thread(target=send_images, args=(picture.stdin,), daemon=True).start()
    speaker = voice.Speaker(log_rows)
    # the music ducks whenever the voice speaks
    mix = ("[1:a]aresample=44100,asplit[say][key];[0:a]volume=0.25[music];"
           "[music][key]sidechaincompress=threshold=0.01:ratio=20:attack=100:release=800[quiet];"
           "[quiet][say]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.9[sound]")
    # The sound inputs are listed first so their clock starts with the picture's. Listed after it, they
    # opened seconds late and the voice ran ahead of its subtitles.
    sender = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                               "-re", "-stream_loop", "-1", "-f", "concat", "-safe", "0", "-i", playlist(),
                               "-thread_queue_size", "64", "-probesize", "32", "-analyzeduration", "0",
                               "-f", "s16le", "-ar", str(voice.RATE), "-ac", "1", "-i", str(speaker.pipe),
                               "-thread_queue_size", "1024", "-probesize", "200000", "-analyzeduration", "500000",
                               "-f", "mpegts", "-i", "-",
                               "-filter_complex", mix, "-map", "2:v", "-map", "[sound]", "-c:v", "copy",
                               "-c:a", "aac", "-b:a", "128k",
                               "-ar", "44100", "-ac", "2", *target], stdin=picture.stdout)
    picture.stdout.close()
    try:
        refreshed, subtitle = time.monotonic(), ""
        while sender.poll() is None:
            time.sleep(0.3)
            stale = time.monotonic() - refreshed >= 5
            if not stale and speaker.caption == subtitle:
                continue
            try:
                if stale:
                    surround, refreshed = update(number), time.monotonic()
                subtitle = speaker.caption
                put_image(surround, subtitle)
            except (subprocess.SubprocessError, ValueError):
                pass  # the game is busy saving or loading
    finally:
        speaker.close()
        picture.kill()
        sender.terminate()
        sender.wait()
        # killing "docker exec" does not stop the ffmpeg inside the container
        subprocess.run(["docker", "exec", fort.NAME, "pkill", "-f", "x11grab"], check=False, capture_output=True)
    if not live and not out.exists():
        raise SystemExit("recording failed")


if __name__ == "__main__":
    main()
