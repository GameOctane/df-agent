#!/usr/bin/env python3
"""The clueless overseer: a model that learns the game by playing it badly.

Pause, look, act, run a few days, note what changed. Time stops sooner for what the game would alert a
player to, and the model gets a turn then. Each turn the standing rules and the next
procedure step in its rulebook (rulebook.py) run by themselves; the model is asked to pick an action
only when the book has nothing to do (or has been trying with no result: outcomes.py; or drink or food is 0),
and to rewrite the book when something goes wrong.

Usage: DF_NAME=df-lab ./overseer.py [--random] [--turns N] [--days N] [--model NAME] [--new] [--stream]
--stream is for watching: normal speed, and the game keeps running while the model thinks.
An unfinished fort is saved after every turn and carried on next time; --new abandons it.
--random picks without a model, to check that the actions themselves do something.
Writes runs/overseer/<time>/log.jsonl; the book is runs/overseer/rulebook.json, lessons notebook.json.
For us only, never fed back: runs/overseer/puzzles.txt and stuck.txt (watch.py).
"""
import argparse
import collections
import contextlib
import json
import sys
import os
import random
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request

import clean
import deaths as death_log
import fort
import outcomes
import rulebook
import tutorial
import viewers
import watch
import wiki
from run import wait_for_fort, when

HOME = fort.ROOT / "runs" / "overseer"
DAY = 1200  # ticks
YEAR_DAYS = 336
DAILY_CALLS = 2000 # hard limit on model calls per calendar day

RULES = """You are the overseer of a dwarf fortress that began with seven dwarves. Your only goal: keep them alive
as long as possible. You do not know this game well. Learn from what happens.
You give orders one at a time, up to three before time passes; to give one, you open menus and pick numbered
entries. Dwarves carry an order out when they can, which takes days. Building and making things needs materials.
Write in plain English only."""

# Said at the top of each turn's first question (not in the reviews, which have no such field).
WIKI_NOTE = ("A player can also read the Dwarf Fortress wiki, a web page about this game. To look something up, write "
             "a few words in look_up when you are asked to choose; your choice is then not used.")


def save_stocks(look):
    """Leave the fort's stock where chat's !stock can read it. The look is already made: no extra game query."""
    new = HOME / "stocks.json.new"
    new.write_text(json.dumps(look["stocks"]))
    new.replace(HOME / "stocks.json")


# --- what happened -------------------------------------------------------------------------

def changes(before, after, events):
    """Plain facts about what differs between two looks, for the journal."""
    found = []
    for name, value in after["stocks"].items():
        old = before["stocks"].get(name, value)  # a look from before the game counted it says nothing
        if value != old:
            found.append(f"{rulebook.said(name)} {old}->{value}")
    for name, count in (after["buildings"] or {}).items():
        if "not built" not in name and count > (before["buildings"] or {}).get(name, 0):
            found.append(f"finished: {name}")
    found += [f for f in after.get("farms") or [] if f not in (before.get("farms") or [])]
    old_rooms = set(before["rooms"] or [])
    found += [r for r in after["rooms"] or [] if r not in old_rooms]
    found += sorted({e for e in events if "cancels " in e})[:3]
    return "; ".join(found) or "nothing changed"


MOODS = {"Anguished", "Horrified", "Grieving", "Shaken"}  # feelings, not lessons


def new_gifts(since):
    """What viewers have sent since then (curveballs.py writes it down)."""
    path = HOME / "gifts.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    return [r for r in rows if r["at"] > since]


def cancelled(events, limit=6):
    """The game's cancellation messages, without names, with how often each came."""
    counts = collections.Counter(re.sub(r"^.*?cancels ", "", e).rstrip(".").replace("unknown material ", "")
                                 for e in events if "cancels " in e)
    return "; ".join(f"{text} (x{n})" if n > 1 else text for text, n in counts.most_common(limit))


BLOWS = re.compile(r"\b(attacks|misses|bites|punches|kicks|scratches|snatches|grabs|shakes|locks|bends|throws|leaps|"
                   r"collides|releases|strikes)\b|has been (torn|opened)|The force ")


def important(news, limit=8):
    """The latest announcements; blow-by-blow fighting gives way to everything else."""
    if len(news) <= limit:
        return news
    rest = [e for e in news if not BLOWS.search(e)]
    keep = set(rest[-limit:] if len(rest) >= limit else rest + [e for e in news if e not in rest][-(limit - len(rest)):])
    return [e for e in news if e in keep]


def trouble(events):
    """Why the game says a job could not be done, without the dwarf's name."""
    found = []
    for text in events:
        match = re.search(r"cancels (.+?): (.+?)\.?$", text)
        if match and match[2] not in MOODS:
            found.append(f"'{match[1].replace('unknown material ', '')}' was cancelled: {match[2]}.")
    return found


# --- the notebook --------------------------------------------------------------------------

def load_book():
    path = HOME / "notebook.json"
    return json.loads(path.read_text()) if path.exists() else {"forts": 0, "lessons": []}


def drop_rethinks(book, pages):
    """A rethink's paragraph is kept in the rulebook's own history, not among the lessons it learned: older ones
    saved there before would otherwise be read back, over and over, as if they were facts."""
    thoughts = {t.get("thought", "").strip() for t in pages.get("thoughts", [])} - {""}
    gone = [x for x in book["lessons"] if x.get("own") and x["text"].strip() in thoughts]
    book["lessons"] = [x for x in book["lessons"] if x not in gone]
    return len(gone)


def save_book(book):
    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / "notebook.json").write_text(json.dumps(book, indent=1, ensure_ascii=False) + "\n")


def note(book, text):
    """Keep a lesson once, counting how often it comes up."""
    for lesson in book["lessons"]:
        if lesson["text"] == text:
            lesson["seen"] += 1
            return
    book["lessons"].append({"fort": book["forts"], "text": text, "seen": 1})


OWN_KEPT, OWN_SHOWN = 20, 5
WORKED_KEPT, WORKED_SHOWN = 6, 2
ENOUGH = ("meals", "drink")  # the stocks whose rising is plainly good news for a fort


def worked(book, day, moves, before, after):
    """Keep a fact when meals or drink went up after orders: what was ordered, and the game's own numbers.
    It says what followed, not what caused it, and gives no advice; it only stops a good turn being forgotten
    when the last six lines of the journal move on (refusals are kept the same way)."""
    rises = [f"{rulebook.said(n)} {before['stocks'][n]}->{after['stocks'][n]}" for n in ENOUGH
             if n in before["stocks"] and after["stocks"].get(n, 0) > before["stocks"][n]]
    if not rises or not moves:
        return
    text = f"On day {day} you ordered {', '.join(moves)}, and the game then showed {', '.join(rises)}."
    book["lessons"].append({"fort": book["forts"], "text": text, "seen": 1, "worked": True})
    for old in [x for x in book["lessons"] if x.get("worked")][:-WORKED_KEPT]:
        book["lessons"].remove(old)


def drop_stale(book, offered):
    """A refusal is only true until the game offers that order without a 'needs' note. Forget it then, with the
    conclusion drawn from it. Nothing is added: it only stops a lesson that is no longer true from being shown."""
    ready = {t.split(" (needs")[0] for t in offered if "(needs" not in t}
    def stale(x):
        m = re.match(r"'(.+)' was refused", x["text"])
        if m and not x.get("own"):
            return m.group(1).split(" (needs")[0] in ready
        about = str(x.get("about", ""))
        return bool(x.get("own") and "(needs" in about and about.split(" (needs")[0] in ready)
    gone = [x for x in book["lessons"] if stale(x)]
    book["lessons"] = [x for x in book["lessons"] if x not in gone]
    return [x["text"] for x in gone]


def keep(book, text, about):
    """Keep what the model itself concluded. A newer conclusion about the same thing replaces the old one."""
    if not text:
        return
    book["lessons"] = [x for x in book["lessons"] if not (x.get("own") and x.get("about") == about)]
    book["lessons"].append({"fort": book["forts"], "text": text, "seen": 1, "own": True, "about": about})
    for old in [x for x in book["lessons"] if x.get("own")][:-OWN_KEPT]:
        book["lessons"].remove(old)


def lessons_for_prompt(book, limit=10):
    # its own latest conclusions first, then the latest good turns, then the most repeated facts
    own = [x for x in book["lessons"] if x.get("own")][::-1][:OWN_SHOWN]
    good = [x for x in book["lessons"] if x.get("worked")][::-1][:WORKED_SHOWN]
    facts = sorted((x for x in book["lessons"] if not x.get("own") and not x.get("worked")),
                   key=lambda x: -x["seen"])
    return [x["text"] for x in own + good + facts[:limit - len(own) - len(good)]]


# --- the model -----------------------------------------------------------------------------

def count_call():
    path = HOME / "calls.json"
    today = time.strftime("%Y-%m-%d")
    used = json.loads(path.read_text()) if path.exists() else {}
    if used.get(today, 0) >= DAILY_CALLS:
        raise SystemExit("daily model limit reached")
    HOME.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({today: used.get(today, 0) + 1}))


def ask(model, prompt, schema, tokens=180, chat=None):
    """One answer, as parsed JSON. Pass the same list as chat to carry on a conversation: the model then
    reads only what is new, instead of the whole fort again."""
    count_call()
    chat = [] if chat is None else chat
    if not chat:
        watch.saw(prompt)
    chat.append({"role": "user", "content": prompt})
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        json.dumps({"model": model, "messages": chat, "stream": False, "think": False,
                    "format": schema, "keep_alive": "10m",
                    "options": {"temperature": 0.7, "num_thread": 8, "num_predict": tokens,
                                "num_ctx": 8192}}).encode(),
        {"Content-Type": "application/json"})
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(request, timeout=1800) as response:
                reply = json.load(response)["message"]
            break
        except urllib.error.HTTPError as error:  # Ollama now and then fails a request; one more try saves the turn
            print(f"(model error {error.code}: {error.read(200).decode(errors='replace')})", flush=True)
            if attempt == 2:
                raise
            count_call()
    chat.append({"role": "assistant", "content": reply["content"]})
    return json.loads(reply["content"])


def english(text):
    """The words we show or read aloud: Latin letters and ordinary punctuation, ending cleanly.

    Models sometimes drift into another script, or run into the length limit mid-sentence."""
    foreign = re.search(r"[^\x20-\u024F\u2010-\u2027]", text)
    if foreign:
        text = text[:foreign.start()]
    text = " ".join(text.split())
    if clean.bad(text):
        return ""
    if text and not re.search(r"""[.!?]["')]*$""", text):
        end = max(text.rfind(mark) for mark in ".!?")
        text = text[:end + 1] if end > 0 else text.rsplit(" ", 1)[0] + "..."
    return text


NO_LOOKUP = {"", "none", "no", "nothing", "n a", "na", "null", "nil", "no lookup", "not needed", "false", "-"}


def look_up_words(text):
    """What she wants looked up, as she wrote it: the optional field is often filled with 'none' when she wants
    nothing, and english() would cut a short phrase's last word."""
    words = re.sub(r"[^\w\s'-]", " ", str(text or "")).lower()
    words = " ".join(words.split())[:40]
    return "" if words in NO_LOOKUP else words


def by_name(items, most=8):
    """ "  [name 40, name 20]", the biggest first; the rest summed, so a long list stays short."""
    found = sorted((items or {}).items(), key=lambda x: (-x[1], x[0]))
    most += len(found) == most + 1  # one left over is shorter named than summed
    named = [f"{name} {n}" for name, n in found[:most]]
    if found[most:]:
        named.append(f"{len(found) - most} other kinds {sum(n for _, n in found[most:])}")
    return f"  [{', '.join(named)}]" if named else ""


def food_and_drink(seen, before):
    """The two supplies that kill, with which way they are going."""
    def line(label, key_names):
        now = sum(seen["stocks"][k] for k in key_names)
        text = f"{label}: {now}"
        if not now:
            text += f"  (0 = no {label.lower()} left)"
        if before:
            text += f"  (was {sum(before['stocks'][k] for k in key_names)} last turn)"
        return text

    named = seen.get("named") or {}
    return ["Food and drink:", line("Drink", ["drink"]) + by_name(named.get("drink")),
            line("Food", ["meals", "raw food"]) + "".join(
                f"  {g['heading']}:{by_name(g['names'])[1:]}" for g in named.get("food") or []),
            *([f"Unprepared fish: {seen['unprepared_fish']}" + by_name(named.get("unprepared"))]
              if "unprepared_fish" in seen else []),
            f"Thirsty dwarves: {seen.get('thirsty', 0)}. Hungry dwarves: {seen.get('hungry', 0)}."]


def have_note(option):
    """How many of a building already stand, beside the choice to build another."""
    done, coming = option.get("have") or (0, 0)
    said = [f"you have {done}"] if done else []
    said += [f"{coming} not built yet"] if coming else []
    if option.get("seeds"):
        said.append(f"you have {option['seeds']} seed" + ("" if option["seeds"] == 1 else "s"))
    return f" ({', '.join(said)})" if said else ""


def done_times(counts, text):
    """How often each action has been ordered, and how often it was refused."""
    done, refused = counts.get(text, (0, 0))
    said = [f"you have ordered this {done} times"] if done else []
    said += [f"you have tried this {refused} times and it was refused"] if refused else []
    return f" ({'; '.join(said)})" if said else ""


FOUND = 20  # places in the menus it can hold in mind


def remember_where(book, option):
    """Where in the menus it found what it ordered, as a player remembers the way. Only its own finds."""
    if not option.get("menu"):
        return
    what = re.split(r",? (?:in room \d+|outdoors)| \(", option["text"])[0]
    found = book.setdefault("found", {})
    found.pop(what, None)  # the latest goes last
    found[what] = " > ".join(option["menu"])
    for old in list(found)[:-FOUND]:
        del found[old]


TASKS_SHOWN = 3  # of a workshop's own task list, in the game's order; a longer list (over one more) ends in "..."


def task_note(tasks):
    """" (prepare a raw fish, extract from raw fish, catch live fish)": the task names the game lists for a workshop."""
    names = list(dict.fromkeys(t[0] for t in tasks or []))
    if not names:
        return ""
    shown = TASKS_SHOWN + (len(names) == TASKS_SHOWN + 1)  # one left over is shorter named than elided
    return f" ({', '.join(names[:shown])}{', ...' if len(names) > shown else ''})"


def index_text(seen):
    """Every menu, and the names in the build menu, as the game's lists show them. Built from the menus themselves."""
    tops, subs, names = {}, {}, {}  # top menus; the menus inside each; the buildings in each build menu
    for o in seen.get("options") or []:
        path = ["workshop tasks"] if o["cmd"][0] in ("make", "repeat_task", "end_repeat") else o["menu"][:2]
        if path:
            tops.setdefault(path[0], {})
            if len(path) > 1 and path[0] != "build" and o["cmd"][0] not in ("job", "appoint", "slaughter"):
                tops[path[0]].setdefault(path[1], None)
    for entry in seen.get("index") or []:
        names.setdefault(" > ".join(entry["menu"][1:]), []).append(entry["name"] + task_note(entry.get("tasks")))
    if not tops:
        return []
    lines = ["Menus: " + ", ".join(f"{t} ({', '.join(inner)})" if inner else t for t, inner in tops.items())]
    lines += ["build:", *(f"  {path}: {', '.join(list(found))}" if path else f"  {', '.join(found)}"
                          for path, found in names.items())]
    return lines


def prompt_for(seen, snap, journal, lessons, day, before=None, news=(), listed=(), where=(), found=None, given=(),
               alerts=(), record=(), told=None):
    return "\n".join([
        RULES, WIKI_NOTE, "",
        *(index_text(seen) + [""] if index_text(seen) else []),
        "Lessons from your notebook:", *(f"- {x}" for x in lessons or ["none yet"]), "",
        f"Day {day}. Dwarves alive: {snap['population']}, idle: {snap['idle']}. "
        f"Dead: {len(fort.as_list(snap['dead']))}.",
        *food_and_drink(seen, before),
        "What your dwarves are doing now: " + (", ".join(fort.jobs(snap)) or "unknown"),
        f"Dwarves whose mood is Miserable or Unhappy: {snap.get('unhappy', 0)}.",
        "Threats in sight: " + (", ".join(fort.as_list(snap.get("threats"))[:5]) or "none"),
        "Announcements: " + (" / ".join(news) or "none"),
        *(["ALERT, time has stopped for this: " + " / ".join(alerts)] if alerts else []),
        *(seen.get("situation") or []),
        "Cancelled since last turn: " + (seen.get("cancelled") or "nothing"),
        *(["If a refusal or a cancelled job puzzles you, you can look it up in the wiki (look_up)."]
          if seen.get("cancelled") else []),
        "Buildings: " + (", ".join(f"{v} {k}" for k, v in (seen["buildings"] or {}).items()) or "none"),
        "Rooms: " + ("; ".join(seen["rooms"] or []) or "none"),
        "Farms: " + ("; ".join(seen.get("farms") or []) or "none"),
        'Ground level around the start (@). . floor, " shrub, T tree, # wall, ^ slope, ~ water, B building:',
        seen["map"], "",
        "What you ordered lately, and what changed:", *(journal[-6:] or ["nothing yet"]),
        *([f"Your note to yourself, from earlier: {PLAN['text']}"] if PLAN["text"] else []),
        *(["Repeated orders, and the numbers since the first one:", *record] if record else []), "",
        *(["Where you have found things in the menus before:",
           *(f"- {what}: {way}" for what, way in found.items()), ""] if found else []),
        f"The game is paused. You may give up to {ORDERS} orders before time passes. "
        "Choose 'do nothing and wait' to let it pass.",
        *(["Ordered so far in this pause: " + ", ".join(given)] if given else []),
        menu_text(listed, where, told),
    ])


def menu_text(listed, where, told=None):
    """The menu as she sees it. A passage of the game's tutorial is shown once in a conversation: it is already
    in what she has read, and repeating it would crowd the model's memory (8192 tokens) as she goes down."""
    told = set() if told is None else told
    tips = [t for t in tutorial.tips_for(where) if t not in told]
    told.update(tips)
    page, WIKI["page"] = WIKI["page"], ""
    return "\n".join([*([page, ""] if page else []),
                      *(["The game's tutorial says:", *tips, ""] if tips else []),
                      ("Menu: " + " > ".join(where)) if where else "Menu:",
                      *(f"{i}. {text}" for i, text in enumerate(listed, 1)), "",
                      "Give a short reason in your own words, then the number of one entry. If you like, add a short note "
                      "to yourself about what you mean to do next; you will read it again. If you would rather read about "
                      "something in the Dwarf Fortress wiki first, write a few words to look up; your choice is then not "
                      "used, and you are asked again with the page in front of you."])


def branches(options, depth):
    """The entries at one level of the menu: (names of submenus, actions found right here)."""
    menus, leaves = {}, []
    for i, option in enumerate(options):
        if len(option["menu"]) > depth:
            menus.setdefault(option["menu"][depth], []).append(i)
        else:
            leaves.append(i)
    return menus, leaves


WIKI = {"page": ""}  # a page she asked for, shown once in the next question she is asked
LOOKUPS = 2  # pages she may ask for in one turn
PLAN = {"text": ""}  # what it last wrote to itself about what to do next; kept with the save
ORDERS = 3  # orders it may give while the game is paused, as a player queues up several before unpausing
BACKS = 3  # times a turn it may leave a menu, so it cannot go in and out for ever


def choose(model, seen, snap, journal, lessons, day, before=None, news=(), aloud=None, known=None, given=(),
           alerts=(), record=()):
    """Walk down the menu, one question per level, as a player would. Returns (option index, why).

    aloud(menu, why) hears each step on the way down, so the stream can follow the thinking."""
    if not model:
        return random.randrange(len(seen["options"])), "picked at random"
    inside, path, why = list(range(len(seen["options"]))), [], ""
    chat = []  # one conversation down the menus
    told = set()  # tutorial passages already shown in it
    looked = 0  # lookups made this turn
    above, backs = [], 0  # the menus passed through, to leave one as a player does with Escape
    try:
        while True:
            menus, leaves = branches([seen["options"][i] for i in inside], len(path))
            # a menu holding a single action is that action
            entries = [(name, [inside[i] for i in found]) for name, found in menus.items()]
            entries += [(seen["options"][inside[i]]["text"], [inside[i]]) for i in leaves]
            leave = bool(above) and backs < BACKS
            if len(entries) == 1 and not leave:
                if len(entries[0][1]) == 1:
                    return entries[0][1][0], why
                path.append(entries[0][0])
                inside = entries[0][1]
                continue
            listed = [name + (f" ({len(found)} choices)" if len(found) > 1 else
                              have_note(seen["options"][found[0]]) + done_times(seen.get("counts", {}), name))
                      for name, found in entries]
            listed += ["go back"] if leave else []
            schema = {"type": "object", "required": ["why", "choice"], "properties": {
                "why": {"type": "string", "maxLength": 240},
                "plan": {"type": "string", "maxLength": 140},
                "look_up": {"type": "string", "maxLength": 40},
                "choice": {"type": "integer", "enum": list(range(1, len(listed) + 1))}}}
            show_choices(listed)
            prompt = (menu_text(listed, path, told) if chat
                      else prompt_for(seen, snap, journal, lessons, day, before, news, listed, path, known, given,
                                      alerts, record, told))
            answer = ask(model, prompt, schema, tokens=260, chat=chat)
            why = english(answer["why"])
            if answer.get("plan", "").strip():
                PLAN["text"] = english(answer["plan"].strip())
            words = look_up_words(answer.get("look_up"))
            if words and looked < LOOKUPS:
                looked += 1
                WIKI["page"] = wiki.lookup(words, day)
                print(f"        wiki: {words!r}", flush=True)
                if aloud:
                    aloud("the wiki", why)
                continue
            if leave and answer["choice"] == len(listed):
                inside, path = above.pop()
                backs += 1
                if aloud:
                    aloud("the menu before", why)
                continue
            name, found = entries[answer["choice"] - 1]
            if len(found) == 1:
                return found[0], why
            above.append((inside, list(path)))
            path.append(name)
            inside = found
            if aloud:
                aloud(name, why)
    except (ValueError, KeyError, OSError) as error:  # a bad answer costs the turn, not the fort
        return len(seen["options"]) - 1, f"(no usable answer: {type(error).__name__})"


def reflect(model, action, why, refusal):
    """After being told no: one sentence, in the model's own words, to carry forward. Nothing of ours."""
    prompt = "\n".join([RULES, "", f"You chose: {action}", f"Your reason: {why}", f"It was refused: {refusal}.", "",
                        "In one short sentence in your own words, what do you want to remember for next time?"])
    schema = {"type": "object", "required": ["remember"],
              "properties": {"remember": {"type": "string", "maxLength": 160}}}
    try:
        return english(str(ask(model, prompt, schema)["remember"]))
    except (ValueError, KeyError, OSError) as error:
        print(f"        (nothing written down: {type(error).__name__})", flush=True)
        return ""


def writable(book, seen):
    """What the book may name: everything it has done, then what is on the menu now.

    A workshop's tasks down in its own submenus (each metal's weapons and so on) are many hundreds: those it
    may name once it has ordered them."""
    shown = [o for o in seen["options"] if o["cmd"][0] != "make" or len(o["menu"]) <= 2]
    shown.sort(key=lambda o: o["cmd"][0] == "make")  # last, so the long task lists push nothing else off
    names = list(dict.fromkeys(book.get("tried", []) + [rulebook.key(o["cmd"]) for o in shown]))
    return names[:450]


def stats_of(seen, snap, day):
    """The numbers a standing rule may watch."""
    stocks = seen["stocks"]
    return {"drink": stocks["drink"], "food": stocks["meals"] + stocks["raw food"], "meals": stocks["meals"],
            "logs": stocks["logs"],
            "seeds": stocks["seeds"], "empty barrels": stocks["empty barrels"], "beds": stocks["beds"],
            "thirsty": seen["thirsty"], "hungry": seen["hungry"], "idle": snap["idle"],
            "population": snap["population"], "dead": len(fort.as_list(snap["dead"])),
            "threats": len(fort.as_list(snap["threats"])), "unhappy": snap["unhappy"], "day": day}


def troubles(stats, deaths):
    """What has gone wrong, in words. Each is worth rethinking the book, once per fort."""
    found = [f"{d['name']} died ({d['cause']})" for d in deaths]
    found += [f"there is no {name} left" for name in ("drink", "food") if not stats[name]]
    found += [f"dwarves are {name}" for name in ("thirsty", "hungry") if stats[name]]
    if stats["threats"]:
        found.append("a threat is in sight")
    return found


def review(model, book, why, seen, snap, journal, lessons, day, record=()):
    """Ask the model to rewrite its own rulebook. Returns its thought, or None if no usable answer."""
    past = [f"  fort {f['fort']}: {f['days']} days, {f['deaths']} died, book version {f['version']}"
            for f in book["forts"][-6:]]
    stats = stats_of(seen, snap, day)
    actions = writable(book, seen)
    prompt = "\n".join([
        RULES, "",
        "You keep a rulebook. Its procedure and standing rules are carried out for you without asking, "
        "in this fort and every later one. You may change it now.", "",
        *rulebook.text(book), "",
        "Your past forts:", *(past or ["  none"]), "",
        "Lessons from your notebook:", *(f"- {x}" for x in lessons or ["none yet"]), "",
        f"Why you are rethinking: {why}",
        f"Day {day}. " + ", ".join(f"{rulebook.said(k)} {v}" for k, v in stats.items()),
        "In rules, " + ", ".join(f"'{k}' means {v}" for k, v in rulebook.RULE_NOTES.items()) + ".",
        "Buildings: " + (", ".join(f"{v} {k}" for k, v in (seen["buildings"] or {}).items()) or "none"),
        "Farms: " + ("; ".join(seen.get("farms") or []) or "none"),
        *food_and_drink(seen, None),  # by the game's stock headings, as in a turn
        *(seen.get("situation") or []),
        "Cancelled since last turn: " + (seen.get("cancelled") or "nothing"), "",
        *(["Repeated orders, and the numbers since the first one:", *record, ""] if record else []),
        "What happened lately:", *(journal[-10:] or ["nothing yet"]), "",
        "Actions you can write down:", ", ".join(actions), "",
        "Give your thought, then only your changes: the numbers of steps and rules to remove, and what to add. "
        "For a new step, 'at' is the step number it should take (0 = at the end). Everything else stays. "
        "Write only what you have a reason for.",
        "Remove any step that repeats another unless doing it twice really helps. "
        "A long rulebook makes you slow to think."])
    try:
        answer = ask(model, prompt, rulebook.schema(actions), tokens=900)
    except (ValueError, KeyError, OSError) as error:
        print(f"        (could not rewrite the book: {type(error).__name__})", flush=True)
        return None
    answer["thought"] = english(str(answer.get("thought", "")))
    rulebook.rewrite(book, answer, why, book["current"], day, actions)
    rulebook.save(book)
    return book["thoughts"][-1]["thought"]


ASKED = set()  # (fort, day): one question a turn, each pauses the show


def wonder(model, trigger, day, number, record, screens=1):
    """After a rethink, ask what puzzles it (watch.py). For us and the viewers only: never fed back."""
    if not model or (number, day) in ASKED:
        return
    ASKED.add((number, day))
    try:
        with thinking("what puzzles it"):
            answer = english(watch.question(model, trigger, day, number, screens, count_call))
        if answer:
            record(day=day, puzzled=answer)  # nothing that builds a prompt reads this
            print(f"        puzzled: {answer}", flush=True)
    except Exception as error:  # never stop the run for this
        print(f"        (no question asked: {type(error).__name__})", flush=True)


# --- the game ------------------------------------------------------------------------------

THINKING = HOME / "thinking.json"


def show_choices(listed):
    """Let the stream list what is being weighed."""
    if THINKING.exists():
        state = json.loads(THINKING.read_text())
        THINKING.write_text(json.dumps({**state, "choices": listed}))


@contextlib.contextmanager
def thinking(about):
    """Tell the stream what is being pondered and since when, so a quiet spell does not look broken."""
    began = time.time()
    THINKING.write_text(json.dumps({"about": about, "since": began}))
    try:
        yield
    finally:
        THINKING.unlink(missing_ok=True)
        folders = sorted(HOME.glob("2*/log.jsonl"))  # the game was paused all this while: keep count for the stream
        if folders:
            with (folders[-1].parent / "pauses.jsonl").open("a") as out:
                out.write(json.dumps({"about": about, "seconds": int(time.time() - began)}) + "\n")


# --- stopping early --------------------------------------------------------------------------

# A player is stopped by the game's alerts; so is the overseer. These keep one trouble from stopping it
# every few moments: each turn still lets at least GAP pass.
GAP = DAY // 2           # between two stops, and between looks at a fight still going on
SAME = 14 * DAY          # the same alert in the same words does not stop time again for this long
NUISANCE = 84 * DAY      # nor do thieving animals such as kea, which come back all the time
MOST_STOPS = 8           # in one stretch of --days; after that its news waits for the end of it


def new_watch():
    """What it has already been told, so only news stops time. Kept in the checkpoint."""
    return {"told": {}, "units": [], "stopped": -SAME, "stops": 0, "pending": [], "fighting": False}


def notice(watching, s):
    """Put what is new in this look among the things waiting to be told."""
    now = when(s)
    for alert in fort.as_list(s.get("alerts")):
        key = f"{alert['type']}|{alert['text']}"
        quiet = NUISANCE if alert["type"] == "AMBUSH_MISCHIEVOUS" else SAME
        if now - watching["told"].get(key, -quiet) >= quiet:
            watching["told"][key] = now
            watching["pending"].append(alert["text"])
    for unit in fort.as_list(s.get("danger")):
        if unit["id"] not in watching["units"]:
            watching["units"].append(unit["id"])
            watching["pending"].append(f"A threat has come into sight: {unit['name']}.")


def reason_to_stop(watching, s, blows):
    """Why time should stop now, or []. blows: whether any have been struck since the last stop."""
    if when(s) - watching["stopped"] < GAP or watching["stops"] >= MOST_STOPS:
        return []
    fight = watching["fighting"] and blows and fort.as_list(s.get("danger"))
    if not watching["pending"] and not fight:
        return []
    watching["stopped"] = when(s)
    watching["stops"] += 1
    return take_news(watching) or ["The fighting goes on."]


def take_news(watching):
    """The alerts not yet told, each once, the latest six."""
    news = list(dict.fromkeys(watching["pending"]))[-6:]
    watching["pending"] = []
    return news


def play_days(end, events, since, watching):
    """Run the game until the tick `end`, or until there is something to be alerted to; then pause it.

    Returns (the last snapshot, or None if stuck; the alerts to tell the overseer).
    since: the last announcement already seen, so none are missed while the model was thinking."""
    s = fort.snapshot(since)
    events += [e["text"] for e in fort.as_list(s["events"])]
    notice(watching, s)
    last, stuck, blows, why = s["last_report"], 0, False, []
    fort.act("unpause")
    while when(s) < end and s["population"]:
        time.sleep(1)
        before = when(s)
        s = fort.snapshot(last)
        last = s["last_report"]
        new = [e["text"] for e in fort.as_list(s["events"])]
        events += new
        notice(watching, s)
        blows = blows or any(BLOWS.search(e) for e in new)
        why = reason_to_stop(watching, s, blows) if when(s) < end else []
        if why:
            events += fort.as_list(fort.act("popups").get("texts"))
            break
        if s["paused"]:
            events += fort.as_list(fort.act("popups").get("texts"))
            fort.act("unpause")
        stuck = stuck + 1 if when(s) == before else 0
        if stuck >= 3:
            events += fort.as_list(fort.act("popups").get("texts"))
        if stuck >= 40:
            return None, []
    fort.act("pause")
    why = why or take_news(watching)  # what was still waiting when the stretch ran out
    # once told of a threat, a fight is looked in on again for as long as it stays in sight and blows are struck
    watching["fighting"] = bool((why or watching["fighting"]) and fort.as_list(s.get("danger")))
    return s, why


# --- save and resume -----------------------------------------------------------------------

STREAM_SAVE_EVERY = 15 * 60  # seconds
CHECKPOINT = HOME / "checkpoint"  # the game's save plus resume.json, replaced as one folder
SAVES = "/data/Bay 12 Games/Dwarf Fortress/save"


def newest_save():
    """(modified time, folder name) of the game's latest autosave, or (0, None)."""
    out = fort.sh("docker", "exec", fort.NAME, "sh", "-c",
                  f'cd "{SAVES}" && stat -c "%.Y %n" autosave*/world.sav 2>/dev/null || true')
    found = [(float(t), name.rsplit("/", 1)[0]) for t, name in (line.split(" ", 1) for line in out.splitlines())]
    return max(found, default=(0, None))


def checkpoint(state):
    """Save the game and where the overseer is up to. The game must be paused."""
    last = newest_save()[0]
    fort.act("popups")  # the game will not save with a box open
    fort.sh(str(fort.ROOT / "df.sh"), "run", "quicksave")
    for _ in range(60):
        time.sleep(2)
        when_saved, name = newest_save()
        if when_saved > last:
            break
    else:
        print("        (the game did not save; keeping the older checkpoint)", flush=True)
        return
    time.sleep(2)  # let the last files finish
    new, old = HOME / "checkpoint.new", HOME / "checkpoint.old"
    shutil.rmtree(new, ignore_errors=True)
    fort.sh("docker", "cp", f"{fort.NAME}:{SAVES}/{name}", str(new))
    (new / "resume.json").write_text(json.dumps(state, ensure_ascii=False))
    shutil.rmtree(old, ignore_errors=True)
    if CHECKPOINT.exists():
        CHECKPOINT.rename(old)
    new.rename(CHECKPOINT)
    shutil.rmtree(old, ignore_errors=True)


def saved_state():
    """The state of an unfinished fort, or None."""
    old = HOME / "checkpoint.old"
    if old.exists() and not CHECKPOINT.exists():  # interrupted while swapping
        old.rename(CHECKPOINT)
    path = CHECKPOINT / "resume.json"
    return json.loads(path.read_text()) if path.exists() else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--random", action="store_true")
    ap.add_argument("--model", default="qwen3:8b")
    ap.add_argument("--turns", type=int, default=0, help="stop after this many (0: until the fort ends)")
    ap.add_argument("--days", type=int, default=14, help="game days per turn")
    ap.add_argument("--years", type=float, default=0, help="stop after this long (0: when the fort falls)")
    ap.add_argument("--fort", default="egenber")
    ap.add_argument("--stream", action="store_true", help="normal speed, for watching")
    ap.add_argument("--new", action="store_true", help="abandon the saved fort and start again")
    args = ap.parse_args()
    model = None if args.random else args.model
    if fort.NAME == "df-agent":
        raise SystemExit("set DF_NAME=df-lab")

    if args.new:
        shutil.rmtree(CHECKPOINT, ignore_errors=True)
    state = saved_state()
    folder = HOME / (state["folder"] if state else time.strftime("%Y%m%d-%H%M%S"))
    folder.mkdir(parents=True, exist_ok=True)
    book, pages = load_book(), rulebook.load()
    if drop_rethinks(book, pages):
        save_book(book)
    if model and not state:
        (folder / "log.jsonl").touch()  # first, so the stream never shows the last fort as this one
        book["forts"] += 1
        save_book(book)
    pages["current"] = book["forts"]
    # df.sh looks under saves/, hence the ../ to reach the checkpoint
    fort.sh(str(fort.ROOT / "df.sh"), "start", "../runs/overseer/checkpoint" if state else args.fort)
    unsaved = None  # the last finished turn, while the saved fort is older than it
    try:
        wait_for_fort()
        if not args.stream:
            fort.act("fast")
        fort.act("pause")  # the game waits while the model thinks, as it would for a player
        snap = fort.snapshot()
        start = when(snap)
        seen = fort.game("overseer.lua", "look")
        save_stocks(seen)
        journal, outcome, turn, before, news = [], "stopped", 0, None, []
        history, fired, rethought, day, waiting, waited = {}, {}, set(), 0, None, 0
        skipped = set()  # steps passed over because they could not be done (rulebook.next_step)
        PLAN["text"] = ""
        counts = {}  # action text: [ordered, refused], for the whole fort
        orders, runs = {}, {}  # outcomes.py: each repeated order's first look; each rule's run of firings
        auto = asked_for = 0
        due, watching, alerts = 0, new_watch(), []  # due: the tick at which the stretch of --days ends
        if state:
            start, journal, before, news = state["start"], state["journal"], state["before"], state["news"]
            history, fired, rethought = {}, state["fired"], set(state["rethought"])
            for name, done in state["history"].items():
                history[rulebook.renamed(name)] = history.get(rulebook.renamed(name), 0) + done
            waiting, waited, auto, asked_for = state["waiting"], state["waited"], state["auto"], state["asked_for"]
            skipped, PLAN["text"] = set(state.get("skipped", [])), state.get("plan", "")
            turn, day = state["turn"], state["day"]
            counts = state.get("counts", {})
            if "orders" in state:
                orders, runs = state["orders"], state["tally"]
            else:  # saved before they were kept: they can be told from the log
                rows = (folder / "log.jsonl").read_text().splitlines()
                rows = [json.loads(r) for r in rows if r.endswith("}")]
                # only up to the save: the days after it will be played again
                orders, runs = outcomes.rebuild([r for r in rows if r.get("day", 0) <= state["day"]],
                                                pages["rules"], seen["stocks"])
            due, alerts = state.get("due", 0), state.get("alerts", [])
            watching = state.get("watching") or watching
            seen["cancelled"] = state.get("cancelled", "")
            print(f"carrying on the fort from day {(when(snap) - start) // DAY}", flush=True)
        if not state:
            viewers.carry()  # the names viewers gave dwarves in earlier forts
        last_turn = turn + args.turns
        with (folder / "log.jsonl").open("a") as log:
            def record(**row):
                log.write(json.dumps(row, ensure_ascii=False) + "\n")
                log.flush()

            # a death written down before a reload that the game no longer has did not stand
            written = [json.loads(r) for r in (folder / "log.jsonl").read_text().splitlines() if r.endswith("}")]
            for who in death_log.undone(written, [d["name"] for d in fort.as_list(snap["dead"])]):
                record(day=(when(snap) - start) // DAY, undone=[who])
                print(f"        {who.split(' \"')[0]} did not die after all: the game was reloaded to before it.", flush=True)

            saved_at = 0.0
            gifts_from = state.get("gifts_from") or time.time() if state else time.time()
            told = state.get("told", day // YEAR_DAYS) if state else 0  # game years already looked back on
            seen["counts"] = counts
            while ((not args.years or when(snap) - start < args.years * YEAR)
                   and (not args.turns or turn < last_turn or alerts)):
                # A stop for an alert is an extra turn inside a stretch, not the next one: the procedure, the
                # rules' resting time and the count of turns go by whole stretches.
                regular = when(snap) >= due
                if regular:
                    viewers.keep()
                    turn += 1
                    due = when(snap) + args.days * DAY
                    watching["stops"] = 0
                day = (when(snap) - start) // DAY
                moves, accepted = [], []  # what was ordered this turn (accepted: those the game took)

                def do(who, option, why, look=None):
                    done = fort.game("overseer.lua", "do", *option["cmd"])
                    refused = "" if done["ok"] else f" (failed: {done['message']})"
                    moves.append(option["text"] + refused)
                    tally = counts.setdefault(option["text"], [0, 0])
                    tally[0 if done["ok"] else 1] += 1
                    if model and not done["ok"]:  # a player remembers being told no
                        what = option["text"].split(" (needs")[0]
                        note(book, f"'{what}' was refused: {done['message']}.")
                        save_book(book)
                    first = False
                    if done["ok"]:
                        accepted.append(moves[-1])
                        name = rulebook.key(option["cmd"])
                        outcomes.ordered(orders, option["text"], day, look or seen)
                        if who == "thought":
                            rulebook.picked(pages, runs, name)
                        history[name] = history.get(name, 0) + 1
                        if name not in pages.setdefault("tried", []):
                            first = True
                            pages["tried"].append(name)
                            rulebook.save(pages)
                    record(day=day, who=who, action=option["text"], why=why, ok=done["ok"], first=first)
                    print(f"day {day:>4} [{who}] {option['text']}{refused} | {why}", flush=True)
                    if who == "thought" and not done["ok"] and not why.startswith("(no usable"):
                        with thinking("what went wrong"):
                            learned = reflect(model, option["text"], why, done["message"])
                        if learned:
                            keep(book, learned, option["text"])
                            save_book(book)
                            record(day=day, learned=learned)
                            print(f"        remembers: {learned}", flush=True)
                        wonder(model, f"refused order '{option['text']}': {done['message']}", day, book["forts"],
                               record, screens=2)  # what it chose from, and the refusal
                    return done["ok"]

                autos = 0  # a refused order is no move: the model still gets its turn
                stats = stats_of(seen, snap, day)
                for rule, option in rulebook.triggered(pages, stats, seen["options"], fired, turn, runs):
                    if do("rule", option, f"{rule['stat']} {rule['is']} {rule['number']}"):
                        rulebook.acted(runs, rule, stats[rule["stat"]], day, stats)
                        autos += 1
                if regular:
                    wanted, step = rulebook.next_step(pages, history, seen["options"], skipped)
                    on_hold = bool(step) and outcomes.step_held(runs, step, seen["stocks"])
                    stepped = bool(step) and not on_hold and do("procedure", step, "next step")
                    if stepped:
                        outcomes.step_ran(runs, step, seen["stocks"], day)
                    # a step on hold is not 'not possible': the model has the turn
                    waited = waited + 1 if wanted and not stepped and not on_hold and wanted == waiting else 0
                    waiting = wanted
                    if waited >= rulebook.SKIP_AFTER and wanted not in skipped:
                        skipped.add(wanted)  # the steps after it carry on; it is taken as soon as it is possible
                        print(f"        step '{rulebook.describe(wanted)}' skipped for now", flush=True)
                    autos += stepped
                auto += autos
                # An alert, or nothing done by the book, is its to answer; so is no drink or no food
                # (the numbers the prompt shows) even when a rule or step acted.
                if not autos or alerts or not stats["drink"] or not stats["food"]:
                    if (forgot := drop_stale(book, [o["text"] for o in seen["options"]])):
                        save_book(book)
                        print(f"        no longer true, forgotten: {'; '.join(forgot)}", flush=True)
                    # what the book ordered this turn counts toward the orders; `seen` stays as it was, to tell
                    # afterwards what changed
                    given, now = list(accepted), seen
                    if given and len(given) < ORDERS:  # the menus as they are after those orders
                        now = {**fort.game("overseer.lua", "look"), "counts": counts,
                               "cancelled": seen.get("cancelled", "")}
                    while len(given) < ORDERS:
                        with thinking("its next move"):
                            index, why = choose(model, now, snap, journal, lessons_for_prompt(book), day, before, news,
                                                lambda menu, reason: record(day=day, musing=reason, menu=menu),
                                                book.get("found"), given, alerts,
                                                outcomes.lines(now, orders, runs, pages["rules"],
                                                               stats_of(now, snap, day), day))
                        option = now["options"][index]
                        last = option["cmd"][0] == "wait" or why.startswith("(no usable")
                        if given and last:  # it has ordered enough
                            break
                        do("thought" if model else "random", option, why, now)
                        if model and not why.startswith("(no usable"):
                            remember_where(book, option)
                            save_book(book)
                        asked_for += 1
                        given.append(moves[-1])
                        if last:
                            break
                        if len(given) < ORDERS:  # the menus as they are after that order
                            now = {**fort.game("overseer.lua", "look"), "counts": counts,
                                   "cancelled": seen.get("cancelled", "")}

                for gift in new_gifts(gifts_from):
                    record(day=day, gift=gift["gift"])
                    gifts_from = gift["at"]
                events = []
                dead_before = {d["id"] for d in fort.as_list(snap["dead"])}
                snap, alerts = play_days(due, events, snap["last_report"], watching)
                if alerts:
                    record(day=(when(snap) - start) // DAY, alert=alerts)
                    print(f"        ALERT: {' / '.join(alerts)}", flush=True)
                if snap is None:
                    outcome = "stuck"
                    break
                after = fort.game("overseer.lua", "look")
                after["cancelled"] = cancelled(events)
                after["counts"] = counts
                save_stocks(after)
                what = changes(seen, after, events)
                deaths = [d for d in fort.as_list(snap["dead"]) if d["id"] not in dead_before]
                for d in deaths:
                    what += f"; {d['name']} DIED ({d['cause']})"
                before, seen = seen, after
                news = important([e for e in dict.fromkeys(events) if "cancels " not in e])
                journal.append(f"day {day}: ordered {', '.join(moves) or 'nothing'} -> {what}")
                said = [e for e in dict.fromkeys(events) if "cancels " not in e
                        or any(w in e for w in ("vermin", "No food", "Anguished", "Interrupted by"))]
                record(day=day, changed=what, news=news, said=said, population=snap["population"])
                print(f"        {what}", flush=True)
                if model:
                    for text in trouble(events):
                        note(book, text)
                    worked(book, day, moves, before, seen)
                    for d in deaths:
                        note(book, f"A dwarf died of {d['cause']}.")
                    save_book(book)
                if not snap["population"]:
                    outcome = "fort fell"
                    break
                if model:
                    # a death is always worth a thought; other troubles once per fort
                    found = troubles(stats_of(seen, snap, day), deaths)
                    if waited >= 4:
                        found.append(f"your step '{rulebook.describe(waiting)}' has not been possible for a long time")
                    fresh = [t for t in found if t not in rethought]
                    if fresh:
                        why = "; ".join(fresh)
                        with thinking("its rulebook"):
                            thought = review(model, pages, why, seen, snap, journal, lessons_for_prompt(book), day,
                                             outcomes.lines(seen, orders, runs, pages["rules"],
                                                          stats_of(seen, snap, day), day))
                        if thought is not None:
                            rethought.update(fresh)
                            record(day=day, rethought=why, thought=thought, version=pages["version"])
                            print(f"        RULEBOOK v{pages['version']} ({why}): {thought}", flush=True)
                            print("\n".join("        " + line for line in rulebook.text(pages)), flush=True)
                        wonder(model, f"rethinking: {why}", day, book["forts"], record)
                year = (when(snap) - start) // DAY // YEAR_DAYS
                if model and year > told:
                    log.flush()
                    chronicle(book["forts"], folder, model,
                              publish=args.stream and not os.environ.get("NO_MEMORIALS"), year=year)
                    look_back(model, pages, year, folder, seen, snap, journal, book, day, record,
                              outcomes.lines(seen, orders, runs, pages["rules"],
                                           stats_of(seen, snap, day), day))
                    wonder(model, f"year {year} is over", day, book["forts"], record)
                    told, saved_at = year, 0.0  # save now, so a restart does not tell it twice
                if model:  # look for orders going round in circles; written for us, never shown to it
                    watch.stuck(folder, book["forts"], day, waiting, waited, lambda: fort.game("watch.lua"))
                unsaved = {"folder": folder.name, "start": start, "journal": journal[-20:], "before": before,
                           "news": news, "history": history, "fired": fired, "rethought": sorted(rethought),
                           "waiting": waiting, "waited": waited, "auto": auto, "asked_for": asked_for,
                           "skipped": sorted(skipped), "plan": PLAN["text"],
                           "turn": turn, "day": day, "told": told, "counts": counts, "orders": orders, "tally": runs,
                           "cancelled": seen.get("cancelled", ""), "gifts_from": gifts_from,
                           "due": due, "alerts": alerts, "watching": watching}
                # saving freezes the picture for some seconds, so a stream does it only now and then
                if args.stream and not (args.turns and turn >= last_turn) and time.monotonic() - saved_at < STREAM_SAVE_EVERY:
                    continue
                saved_at = time.monotonic()
                checkpoint(unsaved)
                unsaved = None
        if snap:
            days, dead = (when(snap) - start) // DAY, len(fort.as_list(snap["dead"]))
            result = (f"{days} days, {snap['population']} dwarves alive, {dead} died. "
                      f"Outcome: {outcome}. Moves: {auto} automatic, {asked_for} thought through.")
            print(result)
            (folder / "result.txt").write_text(result + "\n")
            # only a finished attempt counts, and is worth rewriting the book for
            finished = outcome == "fort fell" or args.years and when(snap) - start >= args.years * YEAR
            if finished:
                shutil.rmtree(CHECKPOINT, ignore_errors=True)
            if model and finished:
                pages["forts"].append({"fort": book["forts"], "days": days, "deaths": dead,
                                       "version": pages["version"], "automatic": auto, "thought": asked_for})
                rulebook.save(pages)
                with thinking("what went wrong"):
                    thought = review(model, pages, f"this fort is over. {result}", seen, snap, journal,
                                     lessons_for_prompt(book), day,
                                     outcomes.lines(seen, orders, runs, pages["rules"],
                                                  stats_of(seen, snap, day), day))
                print("Last thought:", thought)
                def last_record(**row):
                    with (folder / "log.jsonl").open("a") as log:
                        log.write(json.dumps(row, ensure_ascii=False) + "\n")

                if thought:
                    keep(book, thought, f"fort {book['forts']} is over")
                    save_book(book)
                    with (folder / "log.jsonl").open("a") as log:
                        log.write(json.dumps({"day": day, "final": thought}, ensure_ascii=False) + "\n")
                wonder(model, "the fort is over", day, book["forts"], last_record)
                print("\n".join(rulebook.text(pages)))
    except KeyboardInterrupt:  # being restarted: save first, or the fort would go back to an earlier day
        if unsaved:
            try:
                fort.act("pause")
                checkpoint(unsaved)
                print("saved before stopping", flush=True)
            except Exception as error:  # the last save still stands
                print(f"(could not save before stopping: {type(error).__name__})", flush=True)
        raise
    finally:
        subprocess.run([str(fort.ROOT / "df.sh"), "stop"], check=False)
    if model and snap and outcome == "fort fell":
        chronicle(book["forts"], folder, model, publish=args.stream and not os.environ.get("NO_MEMORIALS"))


def look_back(model, pages, year, folder, seen, snap, journal, book, day, record, repeated=()):
    """A year has passed: the model may change its rulebook, given only what happened in that year."""
    sys.path.insert(0, str(fort.ROOT / "chronicle"))
    import tell
    rows = [json.loads(line) for line in (folder / "log.jsonl").read_text().splitlines()]
    happened = [f"  day {when_}: {fact}" for when_, _, fact, _ in tell.events(rows, year, limit=200)
                if fact != "The overseer changed its rulebook."]
    why = f"year {year} is over"
    asked = f"{why}. In that year:\n" + "\n".join(happened or ["  nothing of note"])
    with thinking("the year gone by"):
        thought = review(model, pages, asked, seen, snap, journal, lessons_for_prompt(book), day, repeated)
    if thought is not None:
        pages["thoughts"][-1]["why"] = why  # the list of events is for the model, not the screen
        rulebook.save(pages)
        record(day=day, rethought=why, thought=thought, version=pages["version"])
        print(f"        RULEBOOK v{pages['version']} ({why}): {thought}", flush=True)


def chronicle(number, folder, model, publish, year=None):
    """Write the story of a year, or of a fallen fort while its graveyard is on screen. Never stops the show."""
    try:
        sys.path.insert(0, str(fort.ROOT / "chronicle"))
        import tell
        rows = [json.loads(line) for line in (folder / "log.jsonl").read_text().splitlines()]
        with thinking("its chronicle"):
            text = tell.tell(number, rows, model, year, tick=THINKING.touch)  # so it is not taken for stuck
        (folder / (f"chronicle-year-{year}.md" if year else "chronicle.md")).write_text(text)
        if publish:
            tell.publish(number, text, year)
            if year:  # a fallen fort's is sent with its memorial
                tell.push(number, year)
    except Exception as error:
        print(f"(no chronicle: {type(error).__name__}: {error})", flush=True)


if __name__ == "__main__":
    main()
