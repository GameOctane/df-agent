#!/usr/bin/env python3
"""Watching the overseer for bugs in what it is shown. For us only: nothing here reaches the model.

question()  one extra model call after a rethink: does anything it is shown not make sense? -> puzzles.txt
stuck()     plain code: orders going round in circles, in the log -> stuck.txt

Usage: ./watch.py runs/overseer/<time>/log.jsonl     print what the stuck detector finds in a log
Nothing in these files may go into a prompt, the notebook, the rulebook or the journal.
"""
import collections
import json
import pathlib
import re
import sys
import textwrap
import time
import urllib.request

HOME = pathlib.Path(__file__).resolve().parent / "runs" / "overseer"
OLLAMA = "http://127.0.0.1:11434/api/chat"


# --- the question --------------------------------------------------------------------------

QUESTION = ("Is there anything in what you are shown that does not make sense to you? "
            "If nothing, say nothing.")
TIMEOUT = 1200  # seconds; the model is shared and on a CPU, and the show restarts a run quiet for 1800
NOTHING = re.compile(r"\W*(nothing( to (report|say)| (does not|doesn't) make sense)?|none|no|n/a|silence|"
                     r"(no, )?(everything|it all)( here| i am shown)? makes sense( to me)?)?\W*", re.I)

views = collections.deque(maxlen=2)  # the last conversations opened with the model: what it was shown


def saw(prompt):
    views.append(prompt)


def question(model, trigger, day, number, screens, count_call):
    """Ask once and write down a non-empty answer, which is also returned for viewers. Never raises."""
    try:
        shown = list(views)[-screens:]
        if not shown:
            return ""
        prompt = "\n".join(["This is what you were just shown:", "", "\n\n---\n\n".join(shown), "", "---",
                            "That is the end of what you were shown. Do not choose or order anything now.", "",
                            QUESTION])
        count_call()
        request = urllib.request.Request(OLLAMA, json.dumps({
            "model": model, "messages": [{"role": "user", "content": prompt}], "stream": False, "think": False,
            "keep_alive": "10m",
            "options": {"temperature": 0.7, "num_thread": 8, "num_predict": 250, "num_ctx": 8192}}).encode(),
            {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            answer = json.load(response)["message"]["content"].strip()
        if NOTHING.fullmatch(answer):
            return ""
        body = "\n".join(textwrap.fill(line, 100, initial_indent="  ", subsequent_indent="  ")
                         for line in answer.splitlines() if line.strip())
        append("puzzles.txt", f"{stamp()}  fort {number}, day {day}  (after: {trigger})\n{body}\n\n")
        return answer
    except (Exception, SystemExit) as error:  # SystemExit: the daily limit. This must never stop the run
        print(f"        (no question asked: {type(error).__name__})", flush=True)
        return ""


def stamp():
    return time.strftime("%Y-%m-%d %H:%M")


def append(name, text):
    HOME.mkdir(parents=True, exist_ok=True)
    with (HOME / name).open("a") as out:
        out.write(text)


# --- the stuck detector --------------------------------------------------------------------

# how many times before it is flagged; each later level is double, so it is not said every turn
MADE, REPEATED, REFUSED, WAITING = 10, 20, 5, 20

# what the stocks it is shown are called, and the game's item type for what they leave out
SHOWN = {"bed": "beds", "chair": "chairs", "table": "tables", "door": "doors", "log": "logs", "wood": "logs",
         "drink": "drink", "meal": "meals", "seed": "seeds", "barrel": "empty barrels"}
IN_GAME = {"mechanism": "TRAPPARTS", "block": "BLOCKS", "bucket": "BUCKET", "chain": "CHAIN", "barrel": "BARREL",
           "bin": "BIN", "bed": "BED", "chair": "CHAIR", "table": "TABLE", "door": "DOOR"}
STOCKS = ["drink", "meals", "raw food", "logs", "seeds", "empty barrels", "beds", "tables", "chairs", "doors"]
CHANGE = re.compile(rf"(?:^|; )({'|'.join(STOCKS)}) (\d+)->(\d+)")
WORDS = ("why", "musing", "thought", "learned", "final")


def reached(count, first):
    """Whether this count is a level worth saying: first, then 2x, 4x, 8x..."""
    times, rest = divmod(count, first)
    return count > 0 and not rest and not times & (times - 1)


def product(order):
    """What a making order makes, in the singular: "construct mechanisms" -> "mechanism". Else ""."""
    if order.startswith("fell "):
        return "log"
    if order.startswith("brew "):
        return "drink"
    if not re.match(r"(construct|make|prepare|forge|assemble) ", order):
        return ""
    return order.split(" (")[0].split()[-1].rstrip("s")


def lacking(noun, text):
    """The sentence in which it says it is short of this, or ""."""
    cue = (rf"\b(need\w*|lack\w*|requires?|required|without|no|missing|out of|do not have|don't have|obtain)\b"
           rf"[^.;!?]{{0,40}}\b{noun}s?\b")
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if re.search(cue, sentence, re.I):
            return sentence.strip()
    return ""


def timeline(rows):
    """Resuming from a save replays some days, and the log keeps both tellings: keep the later one."""
    kept = []
    for row in rows:
        while kept and kept[-1].get("day", 0) > row.get("day", 0):
            kept.pop()
        kept.append(row)
    return kept


def flags(rows):
    """Everything worth flagging, in order: [{key, day, order, count, text, stocks, noun}]."""
    found, stocks, ordered = [], {}, collections.Counter()
    accepted, refused = collections.Counter(), collections.Counter()
    since, said, cancels = {}, {}, collections.defaultdict(collections.Counter)
    made_level = {}

    def flag(kind, day, order, count, text, noun=""):
        names = ["drink", "meals", "raw food", "logs"]
        if noun in SHOWN and SHOWN[noun] not in names:
            names.append(SHOWN[noun])
        parts = [f"{n} {stocks[n][1]}" + (f" (first seen {stocks[n][0]})" if stocks[n][0] != stocks[n][1] else "")
                 for n in names if n in stocks]
        found.append({"key": f"{kind}|{order}|{count}", "day": day, "order": order, "count": count,
                      "text": text, "stocks": ", ".join(parts) or "none recorded yet", "noun": noun})

    for row in timeline(rows):
        day = row.get("day", 0)
        for name, old, new in CHANGE.findall(row.get("changed", "")):
            stocks[name] = (stocks.get(name, (int(old),))[0], int(new))
        for part in row.get("changed", "").split("; "):
            match = re.search(r"cancels (.+?): (.+?)\.?$", part)
            if match:
                for noun in since:
                    if re.search(rf"\b{noun}s?\b", match[1]):
                        cancels[noun][match[2]] += 1
        for noun in since:
            for key in WORDS:
                sentence = lacking(noun, str(row.get(key, "")))
                if sentence:
                    said[noun] = (day, sentence)
        step = re.search(r"your step '(.+?)' has not been possible", str(row.get("rethought", "")))
        if step:
            flag("step", day, step[1], 1, f"a step of its rulebook has not been possible for a long time: {step[1]}")

        action = row.get("action", "")
        if not action or action.startswith("do nothing"):
            continue
        order = action.split(" (needs")[0]
        if not row.get("ok", True):
            refused[order] += 1
            if reached(refused[order], REFUSED):
                needs = re.search(r"\((needs .+?)\)", action)
                flag("refused", day, order, refused[order], f"refused {refused[order]} times"
                     + (f" ({needs[1]})" if needs else ""), product(order))
            continue
        accepted[order] += 1
        ordered[order, row.get("who", "?")] += 1
        count, noun = accepted[order], product(order)
        who = ", ".join(f"{n} by {w}" for (o, w), n in ordered.items() if o == order)
        if noun:
            since.setdefault(noun, day)
        level = MADE * 2 ** len(made_level.get(order, []))
        if noun and count >= level and noun in said and said[noun][0] >= (made_level.get(order) or [0])[-1]:
            made_level.setdefault(order, []).append(day)
            text = (f"accepted {count} times ({who}), yet it still says it is short of {noun}s. "
                    f'Day {said[noun][0]}: "{said[noun][1]}"')
            if cancels[noun]:
                text += " Cancelled jobs seen: " + ", ".join(f"{why} (x{n})" for why, n in cancels[noun].most_common(3))
            if noun not in SHOWN:
                text += f" It is shown no count of {noun}s."
            flag("lacking", day, order, level, text, noun)
            found[-1]["count"] = count
        if reached(count, REPEATED) and not (found and found[-1]["key"].startswith(f"lacking|{order}|")
                                             and found[-1]["count"] == count and found[-1]["day"] == day):
            flag("repeated", day, order, count, f"accepted {count} times ({who})", noun)
    return found


def entry(f, where, true_counts=None):
    text = f"{where}, day {f['day']}  {f['order']}  x{f['count']}\n"
    text += textwrap.fill(f["text"], 100, initial_indent="  ", subsequent_indent="  ") + "\n"
    text += f"  stocks it was shown: {f['stocks']}\n"
    kind = IN_GAME.get(f["noun"])
    if kind and true_counts is not None:
        text += f"  really in the fort when this was written: {true_counts.get(kind, 0)} {f['noun']}s\n"
    return text + "\n"


def stuck(folder, number, day, waiting, waited, count_items=None):
    """After a turn: write down what is new. count_items() asks the game for {item type: count}. Never raises."""
    try:
        rows = [json.loads(line) for line in (folder / "log.jsonl").read_text().splitlines() if line.endswith("}")]
        found = flags(rows)
        if waiting and reached(waited, WAITING):
            found.append({"key": f"waiting|{waiting}|{waited}", "day": day, "order": waiting, "count": waited,
                          "noun": "", "stocks": "see the log",
                          "text": f"the next step of its rulebook has not been possible for {waited} turns"})
        path = HOME / "stuck-seen.json"
        seen = json.loads(path.read_text()) if path.exists() else {}
        done = set(seen.get(folder.name, []))
        new = [f for f in found if f["key"] not in done]
        if not new:
            return
        true_counts = None
        if count_items and any(f["noun"] in IN_GAME for f in new):
            try:
                true_counts = count_items()
            except Exception as error:
                print(f"        (could not count items: {type(error).__name__})", flush=True)
        append("stuck.txt", "".join(f"{stamp()}  " + entry(f, f"fort {number}", true_counts) for f in new))
        path.write_text(json.dumps({folder.name: sorted(done | {f["key"] for f in new})}))
    except Exception as error:  # never stop the run for this
        print(f"        (stuck check failed: {type(error).__name__})", flush=True)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    log = pathlib.Path(sys.argv[1])
    rows = [json.loads(line) for line in log.read_text().splitlines() if line.endswith("}")]
    for found in flags(rows):
        print(entry(found, f"run {log.parent.name}"), end="")


if __name__ == "__main__":
    main()
