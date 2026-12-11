"""The year as a story: the game's own announcements, season by season, told by the local model.

The deeds are picked by code from what the game said. The model only tells them; a telling that brings in a
name, a number or a death the deeds do not hold is thrown away and the plain deeds are printed instead."""
import json
import os
import re
import subprocess
import urllib.request

import clean
import write
from fort import ROOT

SEASONS = ("Spring", "Summer", "Autumn", "Winter")
FIGHT = re.compile(r"\b(attacks|misses|bites|punches|kicks|scratches|snatches|grabs|shakes|locks|bends|throws|"
                   r"leaps|collides|latches|tackles|strikes|stabs|slashes)\b.*[!.]|gives in to pain|"
                   r"explodes into gore|collapses|I must withdraw|Help!|become enraged|slams into")
DECISIVE = re.compile(r"gives in to pain|explodes into gore|skull collapses|slams into|become enraged|"
                      r"Help! +Save me|has been struck down")
PLAIN = re.compile(r"have married|has given birth|has adopted|has grown to become|out of food|no migrants|"
                   r"migrants have arrived|has struck|You have struck|liaison|caravan from|need a trade depot|"
                   r"embarked on their journey|left unhappy|has been found|struck down|You have arrived|"
                   r"Hunting vermin|No food available|Anguished|Interrupted by|tantrum|melancholy|insane|"
                   r"strange mood|has created|ghost|stolen")
WHO = re.compile(r"^([^:,\[\]]{3,40}), ([A-Z][\w' ]+?)(?= cancels|:| has | is |$)")
ONCE = ("Hunting vermin", "No food available", "Anguished", "Interrupted by", "out of food")


def ordinary():
    """English words, from the game's own word list, so a poetic capital is not taken for an invented name."""
    words = set("hunger thirst famine winter spring summer autumn feathered second plunder fate saga kin".split())
    try:
        text = subprocess.run(["docker", "exec", os.environ.get("DF_NAME", "df-lab"), "cat",
                               "/opt/df/data/vanilla/vanilla_languages/objects/language_words.txt"],
                              capture_output=True, text=True, errors="replace", timeout=60, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return words
    for forms in re.findall(r"\[(?:NOUN|VERB|ADJ|PREFIX):([^\]]+)\]", text):
        words |= {w.lower() for w in re.findall(r"[A-Za-z]+", forms)}
    return words


ORDINARY = ordinary()
NUMBER_WORDS = set(write.NUMBERS) - {"north", "south", "east", "west", "half"}


def from_game():
    """[(day, text)] for everything the game still remembers announcing. [] if it cannot be asked."""
    lua = ("local r=df.global.world.status.reports if #r==0 or not r[0].text:find('Dwarven Outpost') then return end "
           "local t0=r[0].year*403200+r[0].time for _,x in ipairs(r) do "
           "print('@'..math.floor((x.year*403200+x.time-t0)/1200)..'|'..dfhack.df2utf(x.text)) end")
    try:
        out = subprocess.run([str(ROOT / "df.sh"), "run", "lua", lua], capture_output=True, text=True,
                             timeout=60, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [(int(d), t) for d, t in re.findall(r"@(\d+)\|([^\n\x1b]+)", out)]


def folk():
    """[(name, "name, trade: details")] of the fort's dwarves, living and dead. [] on any trouble."""
    try:
        out = subprocess.run([str(ROOT / "df.sh"), "run", "lua", "-f", "/opt/df/agent/folk.lua"],
                             capture_output=True, text=True, errors="replace", timeout=60, check=True).stdout
        found = []
        for name, trade, details in re.findall(r"@([^|\n\x1b]+)\|([^|\n\x1b]*)\|([^\n\x1b]*)", out):
            # the fact check allows the telling any word it was given, so no numbers are given
            details = [d for d in details.split("; ") if d and not re.search(r"\d", d)
                       and not NUMBER_WORDS & set(re.findall(r"[a-z]+", d.lower()))]
            if details and not clean.bad(f"{name} {' '.join(details)}"):
                name = name.replace("`", "'")  # as in the deeds
                found.append((name, f"{name}, {trade}: {'; '.join(details)}."))
        return found
    except Exception:  # the saga is told with or without them
        return []


def cast(people, facts, most):
    """Those the deeds name; a few others if they name none."""
    named = [line for name, line in people if any(name in f for f in facts)]
    return named[:most] or [line for _, line in people[:3]]


def plainly(text):
    """A cancelled job, as a sentence."""
    m = re.match(r"(.+?), ([^,]+?) cancels (.+?): (.+)\.$", text)
    if not m:
        return text
    name, role, job, why = m[1], m[2].lower(), m[3].lower(), m[4]
    who = f"{name} the {role}"
    if why == "Hunting vermin for food":
        return f"{who} left the work ({job}) to hunt vermin for food."
    if why == "No food available":
        return f"{who} went to give food, and there was none."
    if why == "Anguished":
        return f"{who} was too anguished to work ({job})."
    return f"{who} broke off ({job}): {why[0].lower() + why[1:]}."


def deeds(said):
    """[(day, deed)] from announcements: fights cut to who fought and how it was decided, troubles said once."""
    said = [(d, " ".join(re.sub(r"\[[^\]]*\]", " ", t).split())) for d, t in said]
    roles = {}
    for _, t in said:
        if m := WHO.match(t):
            roles.setdefault(m[2].lower(), set()).add(m[1])
    names = {role: who.pop() for role, who in roles.items() if len(who) == 1}  # two miners: leave "the miner"

    def named(text):
        for role, name in names.items():
            text = re.sub(rf"\b[Tt]he {re.escape(role)}\b", f"{name} the {role}", text)
        return text

    out, seen = [], set()
    for day, text in sorted(dict.fromkeys(said), key=lambda e: e[0]):  # keeps the game's order
        if "You have arrived" in text:
            key = line = "Seven dwarves arrived to found an outpost in the wilderness."
        elif "caravan from" in text:
            key = line = "A supply caravan arrived."
        elif "out of food" in text:
            key, line = "out of food", "The fortress ran out of food."
        elif DECISIVE.search(text):
            line = named(text)
            key = ("gore", line.split(" punches ")[0]) if "into gore" in line else line
        elif PLAIN.search(text):
            key = next((o for o in ONCE if o in text), text)
            line = plainly(text) if " cancels " in text else named(text)
        elif FIGHT.search(text) and " kea " in f" {text.lower()} ":
            who = re.findall(r"\b(miner|woodworker|mason|fisherdwarf|engraver|craftsdwarf|weaponsmith|expedition "
                             r"leader|stray war dog|stray dog|lamb|chinchilla)\b", text.lower())
            if not who:
                continue
            key = ("fought", who[0])
            line = named(f"The {who[0]} fought a kea.")
        else:
            continue
        key = (season(day) if key in ONCE else day // 336, key)  # said again in a later year, it is told again
        if key not in seen:
            seen.add(key)
            out.append((day, line.replace("`", "'")))
    return out


def season(day):
    return (day + 14) // 84  # the fort is founded two weeks into spring


def about_dwarves(text, facts):
    """The telling without its sentences about a creature found dead: a kea may die without a dwarf doing so."""
    creatures = {w for f in facts if f.endswith(" was found dead.")
                 for w in re.findall(r"\w+", f[:-len(" was found dead.")].lower()) if len(w) > 2 and w != "stray"}
    return " ".join(s for s in re.split(r"(?<=[.!?])\s+", text)
                    if not creatures & set(re.findall(r"\w+", s.lower())))


def told(model, name, facts, before, people=()):
    """The season's tale, or None if the model would not keep to the facts."""
    prompt = (
        "You are the chronicler of a dwarf fortress called Egenber, telling its saga aloud. Tell this season as an "
        "epic, vivid story of two to four short paragraphs. Treat small things with great seriousness; a brawl "
        "with a bird is a legend. Use every deed below, in order. You may describe weather, mood and courage, but "
        "invent no events, no deaths, no names and no numbers. A kea is a thieving mountain parrot.\n\n"
        + (f"Last season ended: {before}\n\n" if before else "")
        + ("What is known of some of the dwarves. These are not deeds: use only what fits the deeds, and invent "
           "nothing from them.\n" + "".join(f"- {p}\n" for p in people) + "\n" if people else "")
        + f"The deeds of {name}:\n" + "\n".join(f"- {f}" for f in facts) + "\n\nThe tale:")
    allowed = {w.lower() for w in re.findall(r"\d+|[^\W\d_]+", prompt + " " + " ".join(SEASONS))} | {"i"}
    dead = any(re.search(r"struck down|has been found|died", f) for f in facts)
    for _ in range(2):
        request = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            json.dumps({"model": model, "prompt": prompt, "stream": False, "think": False, "keep_alive": "5m",
                        "options": {"temperature": 0.6, "num_thread": 8, "num_ctx": 8192,
                                    "num_predict": 500}}).encode(),
            {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=1800) as response:
                text = json.load(response)["response"].strip()
        except (OSError, ValueError, KeyError):
            return None
        # a capital inside a sentence is a name; numbers must be the record's own
        # an ordinary word given a capital (Hunger, the Thief) is not a name
        names = {w.lower() for w in re.findall(r"(?<=[\w,;] )([^\W\d_]+)", text) if w[0].isupper()}
        counted = set(re.findall(r"[a-z]+", text.lower())) & NUMBER_WORDS
        wrong = (names - ORDINARY | counted | set(re.findall(r"\d+", text))) - allowed
        if not dead and re.search(r"\b(died|dies|death of|slain|perish\w*|killed|succumbed|corpse)\b",
                                  about_dwarves(text, facts), re.I):
            wrong.add("a death")
        if text and not wrong and not clean.bad(text):
            return text if text[-1] in ".!?\"'" else text[:text.rfind(".") + 1]
        print(f"({name} told again: it brought in {sorted(wrong)})", flush=True)
    return None


def tell(number, said, quotes, model, year=None, tick=lambda: None, extra=()):
    """quotes: [(day, the overseer's own words)]. extra: [(day, deed)] the game does not announce."""
    all_deeds = sorted(deeds(said) + list(extra), key=lambda e: e[0])
    all_deeds = [(d, f) for d, f in all_deeds if not year or (year - 1) * 336 <= d < year * 336]
    lines = [f"# The Saga of Egenber: Fort {number}" + (f", Year {year}" if year else ""), "",
             "*Told by the model. The record under each telling is what happened.*", ""]
    people = folk()
    if people and all_deeds:
        lines += ["## The dwarves", ""] + [f"- {p}" for p in cast(people, [f for _, f in all_deeds], 10)] + [""]
    before = ""
    for s in sorted({season(d) for d, _ in all_deeds}):
        tick()
        name = "the return of spring" if year and s == year * 4 else f"{SEASONS[s % 4]} of year {s // 4 + 1}"
        facts = [f for d, f in all_deeds if season(d) == s][:30]
        tale = told(model, name, facts, before, cast(people, facts, 6)) if model else None
        lines += [f"## {name[0].upper() + name[1:]}", "", tale or "\n".join(f"- {f}" for f in facts), ""]
        for day, thought in quotes:
            if season(day) == s:
                lines += [f"*The overseer, on day {day}:*", f"> {' '.join(thought.split())}", ""]
        if tale:
            lines += ["<details><summary>The record</summary>", ""] + [f"- {f}" for f in facts] + ["", "</details>", ""]
        before = facts[-1]
        print(lines[-1] if not tale else tale, flush=True)
    return "\n".join(lines)
