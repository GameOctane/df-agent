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
import collections
import re
import subprocess
import sys
import threading
import time

from PIL import ImageOps, Image, ImageDraw, ImageEnhance, ImageFont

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


def thinking_for():
    """How long the model has been pondering, as "2m 10s", or "" if it is not."""
    try:
        since = json.loads((HOME / "thinking.json").read_text())["since"]
    except (OSError, ValueError, KeyError):
        return ""
    seconds = int(time.time() - since)
    if not 0 <= seconds < 1800:  # left over from a run that was killed
        return ""
    return f"{seconds // 60}m {seconds % 60:02d}s" if seconds >= 60 else f"{seconds}s"


def pause_stats():
    """(times paused, seconds paused, average seconds) for the current fort, while the model thought."""
    folders = sorted(HOME.glob("2*/log.jsonl"))
    path = folders[-1].parent / "pauses.jsonl" if folders else None
    seconds = []
    if path and path.exists():
        for line in path.read_text().splitlines():
            try:
                seconds.append(json.loads(line)["seconds"])
            except (ValueError, KeyError):
                pass
    return len(seconds), sum(seconds), sum(seconds) // len(seconds) if seconds else 0


def clock(seconds):
    return f"{seconds // 3600}h {seconds // 60 % 60:02d}m" if seconds >= 3600 else f"{seconds // 60}m {seconds % 60:02d}s"


PAGE_SECONDS = 15
CHOICE_SECONDS = 10


PLAIN = (  # the game's menu words, as a sentence for someone who does not play
    (r"(.+): everybody does this", r"Telling every dwarf to work as \1"),
    (r"(.+): one more dwarf", r"Putting one more dwarf on the \1"),
    (r"(.+): one dwarf fewer", r"Taking one dwarf off the \1"),
    (r"(.+): only chosen dwarves", r"Only chosen dwarves may work as \1"),
    (r"(.+): nobody does this", r"Stopping all work by the \1"),
    (r"build: (.+), (outdoors|in room \d+)", r"Building: \1, \2"),
    (r"zone: (.+), (outdoors|in room \d+)", r"Marking out an area: \1, \2"),
    (r"stockpile: (.+), (outdoors|in room \d+)", r"Setting aside space for \1, \2"),
    (r"do nothing and wait", r"Waiting"),
    (r"dig (.+)", r"Digging \1"), (r"fell (.+)", r"Felling \1"), (r"gather (.+)", r"Gathering \1"),
    (r"lay (.+)", r"Laying \1"), (r"appoint (.+)", r"Appointing \1"), (r"slaughter (.+)", r"Slaughtering \1"),
)


def plain_action(text):
    for pattern, said in PLAIN:
        match = re.fullmatch(pattern, text)
        if match:
            return match.expand(said)
    return text[:1].upper() + text[1:]


def grouped(choices):
    """The entries without their places, each said once: "dig a 3x3 room (4 places), ..."."""
    seen = collections.Counter(re.split(r",| in |:? \(| from ", c)[0] for c in choices)
    said = [f"{name} ({n} places)" if n > 1 else name for name, n in seen.items()]
    return ", ".join(said[:10]) + (", ..." if len(said) > 10 else "")


# x, y, width, height of the strip under THE OVERSEER where the jobs scroll by
TICKER = (PANEL[0] + 22, PANEL[1] + 46, PANEL[2] - PANEL[0] - 44, 24)
TICKER_FILE = fort.ROOT / "runs" / "ticker.txt"
TICKER_STEP = 2  # pixels each picture, so it moves evenly


def tick_jobs(snap=None):
    """Hand the video the words to scroll, none without a fort. Written whole then renamed: read for every picture."""
    words = "   \u00b7   ".join(fort.jobs(snap or {})) or " "
    TICKER_FILE.parent.mkdir(parents=True, exist_ok=True)
    new = TICKER_FILE.with_suffix(".new")
    new.write_text(words)
    new.replace(TICKER_FILE)


def ticker():
    """The scrolling strip, drawn as the stream is encoded: that has a steady clock, while the fort's
    pictures arrive in bursts."""
    x, y, width, height = TICKER
    return ("[2:v]split[all][under];"
            f"[under]crop={width}:{height}:{x}:{y},"
            f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf:textfile={TICKER_FILE}:"
            f"reload=1:expansion=none:fontsize=14:fontcolor=0x%02x%02x%02x:" % INK[:3] +
            f"x='w-mod(n*{TICKER_STEP},w+tw)':y=4[strip];"
            f"[all][strip]overlay={x}:{y},format=yuv420p[video]")


def side(draw, rows, book, dead, doing=None):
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
    pondering = thinking_for()
    heading("THE OVERSEER" + (f"  \u00b7  thinking {pondering}" if pondering else ""))
    if doing:
        y += TICKER[3]  # the dwarves' jobs scroll through here: see filters()
    def last_move():
        steps = [r for r in rows if "action" in r or "musing" in r]
        if steps and "musing" in steps[-1]:  # partway down the menus
            say(f"Looking at: {steps[-1]['menu']}", 17, 2, bold=True)
            say(f'"{steps[-1]["musing"]}"', 17, 6)
        elif moves:
            last = moves[-1]
            if last.get("first"):
                say("FIRST TIME EVER", 13, 1, RED, True)
            say(plain_action(last["action"]) + ("" if last.get("ok", True) else " (refused)"), 17, 3, bold=True)
            why = {"procedure": "A step from its own rulebook.",
                   "rule": f"Its own rule: do this when {last['why'].replace(' below ', ' is below ').replace(' above ', ' is above ')}."}
            say(why.get(last["who"], f'"{last["why"]}"'), 17, 6)
        else:
            say("Thinking about its first move...", 16, 2, FADED)

    choices = weighing()  # while the game is still, take turns with the last move: same space, none of the fort hidden
    if choices and int(time.time() // CHOICE_SECONDS) % 2:
        top, real = y, draw
        draw = ImageDraw.Draw(Image.new("RGB", (1280, 720)))  # measure the other view, so nothing below jumps
        last_move()
        bottom, y, draw = y, top, real
        say("Now choosing between:", 17, 1, bold=True)
        say(grouped(choices), 17, 4)
        y = max(y, bottom)
    else:
        last_move()
    y += 10
    heading(f"ITS RULEBOOK  \u00b7  version {book['version']}")
    own = sum(r["who"] in ("procedure", "rule") for r in moves)
    if moves:
        say(f"This fort: {own} moves from the book, {len(moves) - own} thought through", 12, 1, FADED)
    if not book["procedure"] and not book["rules"]:
        say("Blank. Nothing has gone wrong yet.", 15, 2, FADED)
    # The book and the lists below it outgrow the panel, so they take turns.
    turn = int(time.time() // PAGE_SECONDS)
    steps = [(action, len(list(same))) for action, same in itertools.groupby(book["procedure"])]
    entries = [f"{n}. {rulebook.describe(a)}" + (f"  \u00d7{times}" if times > 1 else "")
               for n, (a, times) in enumerate(steps, 1)]
    entries += [f"\u2022 if {r['stat']} {r['is']} {r['number']}: {rulebook.describe(r['do'])}" for r in book["rules"]]
    pages = [entries[i:i + 4] for i in range(0, len(entries), 4)]
    if pages:
        if len(pages) > 1:
            draw.text((left + width, y - 50), f"{turn % len(pages) + 1}/{len(pages)}", font=font(13), fill=FADED, anchor="ra")
        for entry in pages[turn % len(pages)]:
            size = 15  # a long rule gets smaller type before it loses its end
            while size > 12 and font(size).getlength(plain(entry)) > width:
                size -= 1
            say(entry, size)
    y += 10
    news = sorted(headlines(rows) + [(day, text, False) for day, text in deaths_seen()], key=lambda n: n[0])[::-1]
    # as many as there is room for under the fallen, or on their own when taking turns
    below = y + 34 + 21 * max(len(dead[-2:]), 1) + 10 + 34
    fits = max((KEY_TOP - 6 - below) // 20, 0)
    both = bool(news) and fits >= min(len(news), 3)
    news = news[:min(fits if both else (KEY_TOP - 6 - y - 34) // 20, 8)]

    def tell_news():
        heading("NEWS")
        for day, text, _ in news:
            say(f"Day {day}: {text}", 14)

    def fallen_list():
        heading(f"THE FALLEN  \u00b7  {len(dead)}")
        for d in dead[-2:]:
            say(f"\u2020 {d['name'].split(',')[0]}, {d['cause'].lower()}", 15)
        if not dead:
            say("Nobody. Yet.", 15, 1, FADED)

    if news and not both and turn % 2:
        tell_news()
    else:
        fallen_list()
        if news and both:
            y += 10
            tell_news()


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
        size = 14  # a long name gets smaller type before it loses its count
        while size > 11 and font(size).getlength(plain(name)) > width // 2 - 34:
            size -= 1
        count = re.search(r" x\d+$", name)
        tail = count[0] if count else ""
        room = width // 2 - 34 - int(font(size).getlength(tail))
        for text in wrap(name[:len(name) - len(tail)], font(size), room, 1):
            draw.text((x + 29, y + 3), text + tail, font=font(size), fill=INK)


def skin(number, day, s, rows, book, caption, found=()):
    """Everything around the fort picture, as one 720p image."""
    image = Image.new("RGB", (1280, 720), WOOD)
    draw = ImageDraw.Draw(image)
    draw.text((16, 27), f"FORT {number}", font=font(26, True), fill=GOLD, anchor="lm")
    best = max((f["days"] for f in book.get("forts", [])), default=0)
    # level with the fort's name, unless the record has to fit underneath
    draw.text((150, 18 if best else 27), f"Day {day}", font=font(18), fill=CREAM, anchor="lm")
    if best:
        draw.text((150, 32), "NEW RECORD" if day > best else f"record: {best}", font=font(12, True), fill=GOLD)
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
    side(draw, rows, book, fort.as_list(s["dead"]), s.get("jobs"))
    draw_key(image, draw, found)
    changed = [r for r in rows if "changed" in r]
    news = changed[-1]["news"] if changed else []
    for line, y, face, colour in ((caption, 672, font(18, True), CREAM), (news[-1] if news else "", 697, font(14), GOLD)):
        size = face.size  # a long announcement gets smaller type rather than losing its end
        while size > 12 and face.getlength(plain(line)) > 860:
            size -= 1
            face = font(size, y == 672)
        for text in wrap(line, face, 860, 1):
            draw.text((12, y), text, font=face, fill=colour)
    draw.text((1272, 675), "Channel Points: rain, snow, cats, adopt, name a dwarf", font=font(13, True),
              fill=GOLD, anchor="rm")
    draw.text((1272, 692), "An AI learning from nothing.  !why  !rules  !news  !stock", font=font(12, True),
              fill=CREAM, anchor="rm")
    draw.text((1272, 709), "Music: Alexander Nakarada, CC BY 4.0  |  Parchment: Caleb Kimbrough, CC BY 2.0",
              font=font(10), fill=FADED, anchor="rm")
    image.info["paused"] = bool(s.get("paused"))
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


def paused_sign(image):
    """A badge in the corner of the fort picture, so a still game does not look like a broken stream."""
    draw = ImageDraw.Draw(image)
    pondering = thinking_for()
    text = "PAUSED" + (" while it thinks" if pondering else "")
    times, total, _ = pause_stats()  # finished pauses; the one showing now is the next
    if pondering:
        try:
            total += max(0, int(time.time() - json.loads((HOME / "thinking.json").read_text())["since"]))
        except (OSError, ValueError, KeyError):
            pass
        text += f"  \u00b7  #{times + 1}  \u00b7  {clock(total)} total"
    face, x, y = font(20, True), GAME[0] + 14, GAME[1] + 14
    draw.rounded_rectangle((x, y, x + 62 + face.getlength(text), y + 44), 10, fill=(16, 10, 6, 225),
                           outline=GOLD, width=2)
    for bar in (x + 16, x + 28):
        draw.rectangle((bar, y + 12, bar + 7, y + 32), fill=GOLD)
    draw.text((x + 48, y + 22), text, font=face, fill=CREAM, anchor="lm")

# Event cards: a small card over the top-right of the fort picture when something is made or finished.
# For viewers only. The overseer is never told. It fades rather than slides: the fort's pictures reach the
# encoder in bursts of about nine a second, and this surround is only re-sent four times a second.
CARD_HOLD, CARD_FADE, CARD_STEPS = 8.0, 0.6, 6  # seconds on screen, seconds to fade in or out, brightness steps
cards = {"seen": None, "rows": 0, "fort": None, "queue": collections.deque(), "now": None, "since": 0.0}


def card_text(text):
    """What a headline says on a card: its label, and the words."""
    text = re.sub(r"(?<= made), (?=\d+ waiting)", " \u00b7 ", text)
    label = ("FIRST TIME EVER" if text.startswith("First ") else "DONE" if text.endswith(" finished")
             else "MADE" if " made" in text else "NEWS")
    return label, text[:1].upper() + text[1:]


def note_cards(rows, number=None, now=None):
    """Queue a card for each headline not yet seen. The first call only takes stock: history is not replayed."""
    now = time.monotonic() if now is None else now
    keys = [(day, text) for day, text, _ in headlines(rows)]
    first = cards["seen"] is None
    if first or len(rows) < cards["rows"]:  # a new fort's log starts again from nothing
        cards["seen"] = set(keys) if first else set()
    elif number != cards["fort"]:  # the fort changed under us: take stock
        cards["seen"] = set(keys)
    cards["rows"], cards["fort"] = len(rows), number
    for key in keys:
        if key not in cards["seen"]:
            cards["seen"].add(key)
            cards["queue"].append(key[1])


def card_view(now=None):
    """(text, brightness 0..CARD_STEPS, others waiting) for the card showing now, or None."""
    now = time.monotonic() if now is None else now
    hold = CARD_HOLD if len(cards["queue"]) < 3 else 5.0  # catch up when events pile up
    if cards["now"] and now - cards["since"] >= hold:
        cards["now"] = None
    if not cards["now"] and cards["queue"]:
        cards["now"], cards["since"] = cards["queue"].popleft(), now
    if not cards["now"]:
        return None
    age = now - cards["since"]
    bright = min(age / CARD_FADE, (hold - age) / CARD_FADE, 1)
    return cards["now"], max(round(bright * CARD_STEPS), 0), len(cards["queue"])


def draw_card(image, view):
    """The card, at the top right of the fort picture, under the row of the PAUSED badge, which can grow wide."""
    text, step, waiting = view
    if not step:
        return
    label, words = card_text(text)
    left, top, width, _ = GAME
    face, small = font(18, True), font(12, True)
    joined = plain(words.replace(" \u00b7 ", " | ")).replace(" | ", " \u00b7 ")  # wrap() would drop the dot
    lines = [joined] if face.getlength(joined) <= 380 else [x for part in joined.split(" \u00b7 ") for x in wrap(part, face, 380, 2)][:3]
    w = int(max([face.getlength(line) for line in lines] + [small.getlength(label) + 70])) + 34
    h = 44 + 24 * len(lines)
    x, y = left + width - 14 - w, top + 14 + 44 + 10  # below the badge row, however long the badge grows
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle((x, y, x + w, y + h), 10, fill=(16, 10, 6, 225), outline=GOLD, width=2)
    draw.rectangle((x + 14, y + 14, x + 20, y + 24), fill=GOLD)
    draw.text((x + 28, y + 19), label, font=small, fill=GOLD, anchor="lm")
    if waiting:
        draw.text((x + w - 14, y + 19), f"+{waiting} more", font=small, fill=FADED, anchor="rm")
    for i, line in enumerate(lines):
        draw.text((x + 16, y + 44 + 24 * i), line, font=face, fill=CREAM, anchor="lm")
    layer.putalpha(layer.getchannel("A").point(lambda a: a * step // CARD_STEPS))
    image.alpha_composite(layer)


def weighing():
    """The menu entries the model is looking at right now."""
    if not thinking_for():
        return []
    try:
        return json.loads((HOME / "thinking.json").read_text()).get("choices", [])
    except (OSError, ValueError):
        return []


def put_image(surround, subtitle="", view=None):
    left, top, width, height = GAME
    image = surround.convert("RGBA")
    image.paste((0, 0, 0, 0), (left, top, left + width, top + height))  # the window onto the fort
    if surround.info.get("paused"):
        paused_sign(image)
    if view:
        draw_card(image, view)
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


def focus(rows):
    """What the camera should have in mind: [the menu it has open while thinking, its last order]."""
    steps = [r for r in rows if "action" in r or "musing" in r]
    menu = steps[-1]["menu"] if thinking_for() and steps and "musing" in steps[-1] else ""
    order = next((f"{r['day']} {r['action']}" for r in reversed(rows) if "action" in r and r.get("ok", True)), "")
    return [menu, order]


def update(number):
    s = fort.snapshot()
    out = fort.sh("docker", "exec", fort.NAME, "/opt/df/dfhack-run", "lua", "-f", "/opt/df/agent/camera.lua",
                  *focus(log_rows()))
    caption = plain(re.sub(r"\x1b\[[0-9;]*m", "", out))
    time.sleep(0.5)  # let the game redraw after the camera moves
    rows = log_rows()
    day = max([today(s), *(r["day"] for r in rows if "day" in r)])
    note_deaths(day)
    note_cards(rows, number)
    tick_jobs(s)
    seen[:] = [number, today(s), s, rows, rulebook.load(), caption, symbols()]
    return skin(*seen)


seen = []  # what the last update() drew, so the thinking clock can tick without asking the game again


def filters():
    left, top, width, height = GAME
    return (f"[0:v]crop={width // 2}:{height // 2}:{800 - width // 4}:{600 - height // 4},"
            f"scale={width}:{height}:flags=neighbor,pad=1280:720:{left}:{top}[fort];"
            "[fort][1:v]overlay=0:0,format=yuv420p")


def soundtrack():
    """All the music joined into one long file, in a shuffled order. Made once.

    Playing the tracks one by one froze the stream where the sample rate changed between two of them.
    To remake it (after adding music), delete runs/soundtrack.mp3."""
    path = fort.ROOT / "runs" / "soundtrack.mp3"
    if path.exists():
        return str(path)
    tracks = list((fort.ROOT / "music").glob("*.mp3"))
    if not tracks:
        raise SystemExit("no music in music/")
    random.shuffle(tracks)
    path.parent.mkdir(parents=True, exist_ok=True)
    inputs = [x for t in tracks for x in ("-i", str(t))]
    same = "".join(f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo[a{i}];" for i in range(len(tracks)))
    joined = "".join(f"[a{i}]" for i in range(len(tracks))) + f"concat=n={len(tracks)}:v=0:a=1[all]"
    part = path.with_suffix(".part")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", same + joined,
                    "-map", "[all]", "-map_metadata", "-1", "-b:a", "192k", "-f", "mp3", str(part)], check=True)
    part.rename(path)
    return str(path)


def twitch_url():
    env = (pathlib.Path.home() / ".config" / "twitch-stream" / "env").read_text()
    found = re.search(r"""^(?:export )?TWITCH_KEY=["']?([A-Za-z0-9_]+)""", env, re.M)
    if not found:
        raise SystemExit("no TWITCH_KEY in ~/.config/twitch-stream/env")
    return f"rtmp://live.twitch.tv/app/{found[1]}"


FRAME = 1280 * 720 * 3 // 2  # one yuv420p picture
latest = [b""]               # the picture to send next


# the game's announcements worth passing on: (pattern, what to say, rare enough to tell chat)
HEADLINES = (
    (r"caravan from .* (has arrived|is a welcome sight)", "A caravan arrived", True),
    (r"merchants need a trade depot", "Caravan: no depot to unload at", False),
    (r"outpost liaison .* has arrived", "The outpost liaison arrived", True),
    (r"diplomat .* has arrived", "A diplomat arrived", True),
    (r"[Yy]ou have struck ", "{said}", False),
    (r"vile force of darkness|siege", "The fort is under siege", True),
    (r"forgotten beast|titan has come|megabeast|werebeast|has come! ", "{said}", True),
    (r"ambush|snatcher|kobold thief", "{said}", True),
    (r"fey mood|taken by a|has been possessed|withdraws from society|stalk and brood", "{said}", True),
    (r"has created (?!a master)", "{said}", True),
    (r"given birth to (a girl|a boy|twins|triplets)", "{said}", False),
    (r"has risen and is haunting|can be heard howling|put to rest|has been laid to rest", "{said}", False),
    (r"has stolen", "{said}", False),
    (r"has been missing", "{said}", False),
    (r"out of food", "The fort is out of food", False),
)
FIRSTS = {"Well": "well", "Still": "still", "FarmPlot": "farm plot", "Bed": "bed", "Kitchen": "kitchen",
          "TradeDepot": "trade depot", "Carpenters": "carpenter's workshop", "Masons": "mason's workshop"}


def headlines(rows):
    """[(day, text, big)] for this fort, oldest first. big ones are announced in chat. Deaths are told elsewhere."""
    out, people, built = {}, 0, set()
    for r in rows:
        if r.get("rethought"):
            out[(r["day"], f"New rules: {r['rethought']}")] = False
        if "changed" not in r:
            continue
        day, now = r["day"], r.get("population", people)
        # count heads: the game's "migrants have arrived" can be crowded out of a busy fortnight's announcements
        if people and now - people > 1:
            out[(day, f"{now - people} migrants arrived")] = True
        for said in r.get("said", r.get("news", [])):
            for pattern, text, big in HEADLINES:
                if re.search(pattern, said):
                    out[(day, text.format(said=" ".join(said.split())))] = big
                    break
        for kind, before, after in re.findall(r"\b(thrones|beds|tables|doors)(?: not yet placed)? (\d+)->(\d+)", r["changed"]):
            if int(after) > int(before):  # made, and waiting to be placed: stock counts only what is not in use
                made, name = int(after) - int(before), {"thrones": "chair"}.get(kind, kind[:-1])
                out[(day, f"{made} {name}{'s' if made > 1 else ''} made, {after} waiting to be placed")] = False
        for name in re.findall(r"finished: ([^;]+)", r["changed"]):
            kind = re.sub(r"[^A-Za-z]|Workshop$", "", name.strip().replace(" Workshop", "Workshop"))  # "Farm Plot" -> FarmPlot
            if kind in FIRSTS and kind not in built:
                built.add(kind)
                out[(day, f"First {FIRSTS[kind]} finished")] = False
            else:
                out[(day, f"{name.strip()} finished")] = False
        people = now
    return [(day, text, big) for (day, text), big in out.items()]


def deaths_seen():
    """[(day, text)] creatures found dead. For viewers and the chronicle only: the overseer is not told."""
    path = HOME / "deaths.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    return [(r["day"], r["text"][:1].upper() + r["text"][1:]) for r in rows]


def note_deaths(day):
    """Write down any new body in sight."""
    out = fort.sh("docker", "exec", fort.NAME, "/opt/df/dfhack-run", "lua", "-f", "/opt/df/agent/deaths.lua")
    path = HOME / "deaths.jsonl"
    known = {json.loads(line)["id"] for line in path.read_text().splitlines()} if path.exists() else set()
    for number, text in re.findall(r"(\d+)\|([^\n\x1b]+)", out):
        if int(number) not in known:
            with path.open("a") as to:
                to.write(json.dumps({"id": int(number), "day": day, "text": text}) + "\n")


def fort_number():
    path = HOME / "notebook.json"
    return json.loads(path.read_text())["forts"] if path.exists() else 1


def deaths_in(rows):
    """[(name, cause, day)] in order of death, each dwarf once.

    Resuming from a save replays some days and the log keeps both tellings, so the later one wins."""
    found = {}
    for r in rows:
        for part in r.get("changed", "").split(";"):
            if " DIED (" in part:
                who = part.strip().split(",")[0]
                found.pop(who, None)
                found[who] = (who, part.rsplit("(", 1)[1].rstrip(") ").lower(), r["day"])
    return list(found.values())


def fallen(rows):
    """The fort in the log, if everyone in it is dead: (days, [(name, cause, day)], last thought). Else None."""
    counts = [r for r in rows if "population" in r]
    if not counts or counts[-1]["population"]:
        return None
    dead = [(who.split(' "')[0], cause, day) for who, cause, day in deaths_in(rows)]
    thought = next((r["final"] for r in reversed(rows) if r.get("final")), "")
    return counts[-1]["day"], dead, thought


CAUSES = {"hunger": "starved", "thirst": "died of thirst", "bleed": "bled to death", "drown": "drowned"}
BACKDROP = fort.ROOT / "chronicle" / "art" / "isle.jpg"
STONE, STONE_LIGHT, CHISEL = (92, 92, 100), (128, 128, 136), (28, 28, 34)


def memorial(number, lost, subtitle=""):
    """A graveyard for a fallen fort: a stone for each dwarf, and what the overseer made of it."""
    days, dead, thought = lost
    painting = Image.open(BACKDROP).convert("RGB")
    image = ImageOps.fit(painting, (1280, 720), centering=(0.5, 0.5))
    # darker at the top and bottom, where the words are
    shade = Image.new("L", (1, 720))
    for y in range(720):
        shade.putpixel((0, y), int(max(170 * (1 - y / 190), 200 * (y - 430) / 150 if y > 430 else 0, 45)))
    image.paste((6, 5, 8), (0, 0), shade.resize((1280, 720)).point(lambda v: min(v, 215)))
    draw = ImageDraw.Draw(image)

    def centred(x, y, text, size, bold=False, colour=CREAM):
        draw.text((x, y), text, font=font(size, bold), fill=colour, anchor="mm")

    def title(y, text, size, bold, colour):
        draw.text((640, y), text, font=font(size, bold), fill=colour, anchor="mm", stroke_width=3, stroke_fill=(10, 8, 6))

    title(52, f"Here Lies Fort {number}", 54, True, GOLD)
    title(106, f"It stood for {days} days. {len(dead)} dwarves did not leave it.", 23, False, CREAM)

    shown = dead[-14:]
    rows = [row for row in (shown[:7], shown[7:]) if row]
    for r, row in enumerate(rows):
        base = 522 - 118 * (len(rows) - 1 - r)
        for i, (name, cause, day) in enumerate(row):
            x = 640 + int((i - (len(row) - 1) / 2) * 164)
            draw.ellipse((x - 76, base - 8, x + 76, base + 9), fill=(8, 9, 6))
            draw.rounded_rectangle((x - 68, base - 108, x + 68, base), 40, fill=STONE_LIGHT, corners=(True, True, False, False))
            draw.rounded_rectangle((x - 64, base - 103, x + 68, base), 37, fill=STONE, corners=(True, True, False, False))
            size = 19
            while size > 12 and font(size, True).getlength(name) > 120:
                size -= 1
            centred(x, base - 72, name, size, True, (245, 240, 225))
            centred(x, base - 46, CAUSES.get(cause, cause), 14, False, (225, 220, 205))
            centred(x, base - 22, f"day {day}", 13, False, CHISEL)
    if len(dead) > len(shown):
        title(136, f"({len(dead) - len(shown)} more lie unmarked)", 15, False, CREAM)

    draw.rounded_rectangle((90, 540, 1190, 708), 14, fill=(30, 20, 12), outline=GOLD_DARK, width=3)
    words = subtitle or thought
    centred(640, 564, "WHAT IT TOOK FROM THIS" if words else "The overseer is thinking about what went wrong.", 22, True, GOLD)
    for i, line in enumerate(wrap(words, font(19), 1050, 4) if words else []):
        centred(640, 596 + 27 * i, line, 19)
    return image


def card(subtitle=""):
    """What viewers see while no game is running: a memorial for a fallen fort, or a wait for the next."""
    book, lost = rulebook.load(), fallen(log_rows())
    if lost:
        image = memorial(fort_number(), lost, subtitle)
    else:
        image = Image.new("RGB", (1280, 720), (22, 15, 9))
        draw = ImageDraw.Draw(image)

        def centred(y, text, size, bold=False):
            draw.text((640, y), text, font=font(size, bold), fill=CREAM, anchor="mm")

        total = sum(f["deaths"] for f in book.get("forts", []))
        centred(270, "The next expedition is on its way", 46, True)
        centred(350, f"Rulebook version {book['version']}  \u00b7  forts lost: {len(book.get('forts', []))}"
                     f"  \u00b7  dwarves lost in them: {total}", 24)
        centred(420, "It remembers what went wrong. Maybe.", 22)
        for i, line in enumerate(wrap(subtitle, font(22, True), 1100, 6) if subtitle else []):
            centred(525 + 30 * i, line, 22, True)
    # ffmpeg turns it into the same raw form as the game's picture
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1280x720",
                           "-i", "-", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                          input=image.tobytes(), capture_output=True, check=True).stdout


MEMORIALS = fort.ROOT / "docs" / "memorials"


def save_memorial():
    """Keep the fallen fort's graveyard in the project. Returns False if there is no new one."""
    number, lost = fort_number(), fallen(log_rows())
    picture = MEMORIALS / f"fort-{number:03d}.png"
    if not lost or picture.exists():
        return False
    days, dead, thought = lost
    MEMORIALS.mkdir(parents=True, exist_ok=True)
    memorial(number, lost).save(picture)
    index = MEMORIALS / "README.md"
    if not index.exists():
        index.write_text("# The forts\n\nChronicles and graveyards of the overseer's forts, oldest first.\n")
    book = rulebook.load()
    if book.get("forts"):
        progress(book["forts"], MEMORIALS / "progress.png")
    rulebook.PATH.exists() and (MEMORIALS / "rulebook.json").write_text(rulebook.PATH.read_text())
    with index.open("a") as out:
        out.write(f"\n## Fort {number}: {days} days, {len(dead)} dead (rulebook version {book['version']})\n\n"
                  f"![Fort {number}]({picture.name})\n\n" + (f"> {thought}\n" if thought else ""))
    return True


def progress(forts, path):
    """A bar for each fallen fort: how many days it lasted."""
    shown = forts[-40:]
    image = Image.new("RGB", (900, 360), (28, 18, 11))
    draw = ImageDraw.Draw(image)
    draw.text((450, 24), "Days survived, fort by fort", font=font(20, True), fill=GOLD, anchor="mm")
    best = max(max(f["days"] for f in shown), 1)
    step = 840 / max(len(shown), 8)
    for i, f in enumerate(shown):
        x, top = 30 + i * step, 320 - 250 * f["days"] / best
        draw.rectangle((x + 3, top, x + step - 3, 320), fill=GOLD_DARK, outline=GOLD)
        if len(shown) <= 20:
            draw.text((x + step / 2, top - 10), str(f["days"]), font=font(12), fill=CREAM, anchor="mm")
        if len(shown) <= 20 or i % 5 == 0:
            draw.text((x + step / 2, 336), str(f["fort"]), font=font(12), fill=CREAM, anchor="mm")
    image.save(path)


def read_frames(pipe):
    while len(data := pipe.read(FRAME)) == FRAME:
        latest[0] = data


def watch_fort(speaker, stop):
    """Show the fort whenever one is running, and the card when none is."""
    while not stop.is_set():
        try:
            if not fort.snapshot()["population"]:
                raise ValueError("no fort loaded")
            surround = update(fort_number())
        except Exception:  # no game, or everyone in it is dead
            tick_jobs()
            latest[0] = card(speaker.caption)
            stop.wait(1)
            continue
        put_image(surround, view=card_view())
        # The game's container has no network: it makes the picture, and this machine adds sound and sends it.
        picture = subprocess.Popen(["docker", "exec", "-i", fort.NAME, "ffmpeg", "-hide_banner", "-loglevel", "error",
                                    "-thread_queue_size", "256", "-f", "x11grab", "-draw_mouse", "0",
                                    "-framerate", "30", "-video_size", "1600x1200", "-i", ":99",
                                    "-thread_queue_size", "4", "-probesize", "32", "-analyzeduration", "0",
                                    "-f", "image2pipe", "-framerate", str(IMAGE_RATE), "-c:v", "png", "-i", "-",
                                    "-filter_complex", filters(), "-r", "30", "-f", "rawvideo", "-"],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        threading.Thread(target=send_images, args=(picture.stdin,), daemon=True).start()
        threading.Thread(target=read_frames, args=(picture.stdout,), daemon=True).start()
        refreshed, subtitle, ticked, shown = time.monotonic(), "", "", card_view()
        while picture.poll() is None and not stop.wait(0.25 if shown else 0.3):
            if fallen(log_rows()):
                break  # on to the memorial
            stale = time.monotonic() - refreshed >= 5
            view = card_view()
            if not stale and speaker.caption == subtitle and thinking_for() == ticked and view == shown:
                continue
            try:
                ticking, ticked = thinking_for() != ticked, thinking_for()
                if stale:
                    surround, refreshed = update(fort_number()), time.monotonic()
                elif ticking:
                    surround = skin(*seen)
                subtitle, shown = speaker.caption, view
                put_image(surround, subtitle, view)
            except Exception:
                pass  # the game is busy saving or shutting down
        picture.kill()
        # killing "docker exec" does not stop the ffmpeg inside the container
        subprocess.run(["docker", "exec", fort.NAME, "pkill", "-f", "x11grab"], check=False, capture_output=True)
        if not stop.is_set():
            tick_jobs()
            latest[0] = card(speaker.caption)


def send_frames(pipe):
    """Thirty pictures a second by the clock, whatever the game does, so the stream never breaks."""
    due = time.monotonic()
    try:
        while True:
            pipe.write(latest[0])
            due += 1 / 30
            time.sleep(max(due - time.monotonic(), 0))
    except (BrokenPipeError, ValueError):
        pass  # the stream has ended


def watch(sender, patience=45):
    """Wait for the stream to end; end it ourselves if it stops moving."""
    moved = [time.monotonic()]

    def read():
        last = None
        for line in sender.stdout:
            if line.startswith(b"out_time_us=") and line != last:
                last, moved[0] = line, time.monotonic()

    threading.Thread(target=read, daemon=True).start()
    while sender.poll() is None:
        time.sleep(1)
        if time.monotonic() - moved[0] > patience:
            print("the stream stopped moving; ending it", flush=True)
            sender.kill()
    sender.wait()


def main():
    live = sys.argv[1:] == ["--live"]
    if live:
        target = ["-f", "flv", twitch_url()]
    else:
        seconds, out = int(sys.argv[1]), pathlib.Path(sys.argv[2])
        out.parent.mkdir(parents=True, exist_ok=True)
        target = ["-t", str(seconds), "-f", "mp4", str(out)]
    latest[0] = card()
    tick_jobs()  # the file must be there before the encoder starts
    speaker = voice.Speaker(log_rows)
    # the music ducks whenever the voice speaks
    mix = ("[1:a]aresample=44100,asplit[say][key];[0:a]volume=0.25[music];"
           "[music][key]sidechaincompress=threshold=0.01:ratio=20:attack=100:release=800[quiet];"
           "[quiet][say]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.9[sound]")
    # The sound inputs are listed first so their clock starts with the picture's. Listed after it, they
    # opened seconds late and the voice ran ahead of its subtitles.
    sender = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-progress", "pipe:1",
                               "-re", "-stream_loop", "-1", "-i", soundtrack(),
                               "-thread_queue_size", "64", "-probesize", "32", "-analyzeduration", "0",
                               "-f", "s16le", "-ar", str(voice.RATE), "-ac", "1", "-i", str(speaker.pipe),
                               "-thread_queue_size", "64", "-probesize", "32", "-analyzeduration", "0",
                               "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "1280x720", "-framerate", "30", "-i", "-",
                               "-filter_complex", mix + ";" + ticker(), "-map", "[video]", "-map", "[sound]",
                               "-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-b:v", "2500k",
                               "-maxrate", "2500k", "-bufsize", "5000k", "-g", "60", "-keyint_min", "60",
                               "-sc_threshold", "0", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                               "-ar", "44100", "-ac", "2", *target], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    stop = threading.Event()
    watcher = threading.Thread(target=watch_fort, args=(speaker, stop), daemon=True)
    watcher.start()
    threading.Thread(target=send_frames, args=(sender.stdin,), daemon=True).start()
    try:
        watch(sender)
    finally:
        stop.set()
        watcher.join(timeout=30)
        speaker.close()
        sender.terminate()
        sender.wait()
    if not live and (sender.returncode or not out.exists()):
        raise SystemExit("recording failed")
    if live:
        raise SystemExit("the stream ended")


if __name__ == "__main__":
    main()
