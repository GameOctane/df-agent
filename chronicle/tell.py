#!/usr/bin/env python3
"""Tell a fort's story from the overseer's log, for the memorial.

Usage: ./chronicle/tell.py [--plain] FORT_NUMBER runs/overseer/FOLDER [--year=N]     prints the chronicle
--plain skips the model. overseer.py calls tell() itself when a fort falls.
"""
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import clean  # noqa: E402
import saga  # noqa: E402
import write  # noqa: E402
from overlay import CAUSES, MEMORIALS, deaths_in, headlines  # noqa: E402

LIMIT = 24  # model calls are slow here, and the next fort is waiting
DIED = {"killed": "was struck down", "hunger": "has starved to death", "thirst": "has died of thirst", "bleed": "has bled to death",
        "drown": "has drowned"}


YEAR = 336  # days
GIFTS = {"rain": "A viewer called down rain.", "snow": "A viewer called down snow.",
         "adopt": "A viewer adopted an animal.", "namedwarf": "A viewer gave a dwarf their name.",
         "cats": "A viewer sent a flood of cats.", "revive": "A viewer raised their own from the dead.",
         "babies": "A viewer brought on a baby boom.", "speed": "A viewer made the dwarves superfast for a while.",
         "legends": "A viewer made every dwarf legendary.", "caravan": "A viewer called a caravan.",
         "migrants": "A viewer sent migrants.", "mood": "A viewer set a strange mood on a dwarf.",
         "rot": "A viewer sent a rot upon the food."}


def events(rows, year=None, limit=LIMIT):
    """[(day, tone, fact, quote)] worth telling. Facts come only from the log; quotes are the overseer's own.

    year: only that game year (1 is the first), of a fort that is still going."""
    found, done = [(0, "serious", "The dwarves arrived and the fort was founded.", "")], set()
    for r in rows:
        action = r.get("action", "")
        kind = action.split(",")[0].split(":")[0]
        if action and r.get("ok", True) and kind != "do nothing and wait" and kind not in done:
            done.add(kind)
            found.append((r["day"], "serious", f"The overseer first gave this order: {kind}.", ""))
        if r.get("gift"):
            found.append((r["day"], "serious", GIFTS.get(r["gift"], "A gift came from a viewer."), ""))
        if "rethought" in r and r.get("thought"):
            found.append((r["day"], "serious", "The overseer changed its rulebook.", r["thought"]))
    found += [(day, "serious", text.rstrip(".!") + ".", "") for day, text, _ in headlines(rows) if not text.startswith("New rules")]
    for name, cause, day in deaths_in(rows):
        found.append((day, "serious", f"{name.split(' \"')[0]} {CAUSES.get(cause, 'died')}.", ""))
    found.sort(key=lambda e: e[0])
    if year:
        seen, once = set(), []
        for e in found:  # say a repeated thing once a year; thefts once however many there were
            if (year - 1) * YEAR <= e[0] < year * YEAR:
                what = "stolen" if " has stolen " in e[2] else (e[2], e[3])
                if what not in seen:
                    seen.add(what)
                    once.append(e)
        found = once
        if len(found) > limit:
            found = found[-limit:]
        return found
    last = max((r["day"] for r in rows if "day" in r), default=0)
    thought = next((r["final"] for r in reversed(rows) if r.get("final")), "")
    end = (last, "epic", "The fort fell, and no dwarf was left.", thought)
    if len(found) >= LIMIT:  # keep the start, and the latest of the rest
        found = found[:1] + found[-(LIMIT - 2):]
    return found + [end]


def sentence(model, tone, fact):
    """The fact retold by the model, or the plain fact if it added or lost anything."""
    try:
        text = write.ask(model, f"Rewrite this event from a dwarf fortress chronicle as one {tone} sentence "
                                f"of at most 25 words. Keep every fact. Add nothing that happened, no names, "
                                f"numbers, places or reasons.\nEvent: {fact}\nSentence:")
    except (OSError, ValueError, KeyError):
        return fact
    words = lambda s: {w.lower() for w in write.re.findall(r"\d+|[^\W\d_]+", s)}
    added = write.claims(text) - write.claims(fact) - words(fact)
    dropped = write.claims(fact) - words(text)
    return fact if added or dropped or not text or len(text.split()) > 35 or clean.bad(text) else text


def tell(number, rows, model=None, year=None, tick=lambda: None):
    said = saga.from_game() + [(r["day"], text) for r in rows for text in r.get("said", [])]
    if said:  # the story, from the game's own announcements; the plain list below is for when there are none
        quotes = [(r["day"], r["thought"]) for r in rows if "rethought" in r and r.get("thought")
                  and (not year or (year - 1) * YEAR <= r["day"] < year * YEAR)]
        extra = [(r["day"], GIFTS.get(r["gift"], "A gift came from a viewer.")) for r in rows if r.get("gift")]
        # deaths the log saw, in case the game's announcement of one is gone; saga drops those it has
        extra += [(day, f"{name.split(' \"')[0]} {DIED.get(cause, 'has died')}.") for name, cause, day in deaths_in(rows)]
        path = saga.ROOT / "runs" / "overseer" / "deaths.jsonl"  # bodies the game said nothing about
        if path.exists():
            bodies = {}  # one line for each kind of body in a season
            for d in map(json.loads, path.read_text().splitlines()):
                text = d["text"][:1].upper() + d["text"][1:] + "."
                bodies.setdefault((saga.season(d["day"]), d["day"] // YEAR, text), (d["day"], text))
            extra += bodies.values()
        if not year:  # a fallen fort
            last = max((r["day"] for r in rows if "day" in r), default=0)
            extra.append((last, "The fort fell, and no dwarf was left."))
            final = next((r["final"] for r in reversed(rows) if r.get("final")), "")
            quotes += [(last, final)] if final else []
        return saga.tell(number, said, quotes, model, year, tick, extra, saga.decisions(rows, year))
    lines = [f"# The Chronicle of Fort {number}" + (f", Year {year}" if year else ""), ""]
    for day, tone, fact, quote in events(rows, year) or [((year or 1) * YEAR - 1, "serious", "A quiet year passed.", "")]:
        tick()
        lines.append(f"**Day {day}.** {sentence(model, tone, fact) if model else fact}")
        if quote:
            lines.append(f"> {' '.join(quote.split())}")
        lines.append("")
    return "\n".join(lines)


def publish(number, text, year=None):
    """Put it beside the memorials; show.py commits that folder when a fort ends."""
    MEMORIALS.mkdir(parents=True, exist_ok=True)
    name = f"fort-{number:03d}-year-{year}.md" if year else f"fort-{number:03d}-chronicle.md"
    (MEMORIALS / name).write_text(text)
    index = MEMORIALS / "README.md"
    if not index.exists():
        index.write_text("# The forts\n\nChronicles and graveyards of the overseer's forts, oldest first.\n")
    if f"]({name})" not in index.read_text():
        with index.open("a") as out:
            what = f"year {year} of Fort {number}" if year else f"the chronicle of Fort {number}"
            out.write(f"\n[Read {what}]({name})\n")


def push(number, year):
    """Send a year's chapter to GitHub. Only the memorials folder is committed; never stops the show."""
    folder = str(MEMORIALS)
    try:
        for command in (["add", folder], ["commit", "-m", f"Year {year} of fort {number}", "--", folder], ["push"]):
            subprocess.run(["git", "-C", str(HERE.parent), *command], check=True, capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"(chronicle not pushed: {type(error).__name__})", flush=True)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--plain"]
    if len(args) not in (2, 3):
        raise SystemExit(__doc__)
    log = [json.loads(line) for line in (pathlib.Path(args[1]) / "log.jsonl").read_text().splitlines()]
    year = next((int(a[7:]) for a in args[2:] if a.startswith("--year=")), None)
    print(tell(int(args[0]), log, None if "--plain" in sys.argv else "gemma4:12b", year))
