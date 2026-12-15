"""The year as a story: the game's own announcements, season by season, told plainly by the local model,
with the overseer's own decisions beside them.

The deeds are picked by code from what the game said. The model only tells them; a telling that brings in a
name, a number or a death the deeds do not hold is thrown away and the plain deeds are printed instead."""
import difflib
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
DIES = re.compile(r"\bhas (been (struck down|found(,| dead)|shot and killed|killed|slain|murdered|slaughtered|crushed|"
                  r"impaled|encased|executed|hacked|burned|scalded|scared to death)|bled to death|suffocated|drowned|"
                  r"starved|died|succumbed|frozen to death|burned (up|to death))\b")
UNEARTHLY = re.compile(r"\b(haunt\w*|ghost|ghostly|spectr\w*|spectre|phantom\w*|undead|resurrect\w*|reincarnat\w*)\b",
                       re.I)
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
        died = dwarf_death(named(text))
        if died:
            key = line = named(text)
        elif "You have arrived" in text:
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
        # said again in a later year, it is told again; a death is told once
        key = (None if died else season(day) if key in ONCE else day // 336, key)
        if key not in seen:
            seen.add(key)
            out.append((day, line.replace("`", "'")))
    return out


def dwarf_death(text):
    """The game names a dead dwarf; a dead creature is "The ..." or a stray, and speech has a colon."""
    m = DIES.search(text)
    return bool(m) and not text.startswith("The ") and not re.search(r":|\bStray\b|\(Tame\)",
                                                                                 text[:m.start()])


def also(found, extra):
    """The announced deeds and the others, without a death the game has already announced."""
    dead = [f for _, f in found if dwarf_death(f)]
    out = list(found)
    for day, f in extra:
        f = f.replace("`", "'")
        if dwarf_death(f):
            name = f[:DIES.search(f).start()].strip()
            if any(o.startswith((name + ",", name + " the ", name + " has ")) for o in dead):
                continue
        out.append((day, f))
    return out


def season(day):
    return (day + 14) // 84  # the fort is founded two weeks into spring


def about_dwarves(text, facts):
    """The telling without its sentences about a creature found dead: a kea may die without a dwarf doing so."""
    bodies = [f[:-len(" was found dead.")] for f in facts if f.endswith(" was found dead.")]
    bodies += [f[4:m.start()] for f in facts if f.startswith("The ") and (m := DIES.search(f))]
    creatures = {w for body in bodies for w in re.findall(r"\w+", body.lower())
                 if len(w) > 2 and w not in ("stray", "tame", "the")}
    return " ".join(s for s in re.split(r"(?<=[.!?])\s+", text)
                    if not creatures & set(re.findall(r"\w+", s.lower())))


SHOWN = 3  # decisions quoted for each season
REPEATED = 3  # an order given this many times in a season is worth saying


def decisions(rows, year=None):
    """{season: [lines]}: what the overseer chose, with its reason word for word. Picked by code, not told.

    The order it gave most (if over and over), then orders it gave for the first time in the fort."""
    kept = []
    for row in rows:  # resuming from a save replays days: keep the later telling
        while kept and kept[-1].get("day", 0) > row.get("day", 0):
            kept.pop()
        kept.append(row)
    seasons = {}
    for r in kept:
        day = r.get("day", 0)
        if r.get("who") == "thought" and r.get("action") and r.get("why") and r["action"] != "do nothing and wait" \
                and (not year or (year - 1) * 336 <= day < year * 336):
            seasons.setdefault(season(day), []).append(r)
    out = {}
    for s, chosen in seasons.items():
        again = {}
        for r in chosen:
            again.setdefault(r["action"], []).append(r)
        most = max(again.values(), key=len)
        picks = [(most[-1], len(most))] if len(most) >= REPEATED else []
        for r in chosen:
            if len(picks) < SHOWN and r.get("first") and r["action"] not in [p["action"] for p, _ in picks]:
                picks.append((r, 1))
        lines = []
        for r, times in sorted(picks, key=lambda p: p[0]["day"]):
            why = " ".join(r["why"].split())
            if clean.bad(why):
                continue
            count = f", ordered {times} times this season" if times > 1 else ""
            failed = "" if r.get("ok", True) else " (refused)"
            lines.append(f'- Day {r["day"]}, **{r["action"]}**{failed}{count}: "{why}"')
        if lines:
            out[s] = lines
    return out


def first_things(facts):
    """Deaths, then births and marriages, then the rest. Animals growing up are not news."""
    facts = [f for f in facts if "has grown to become" not in f]
    return sorted(facts, key=lambda f: 0 if dwarf_death(f) else 1 if re.search(r"given birth|have married", f) else 2)


def proper(deed):
    """The words of the dwarves' names in a deed: whoever it is about must still be named in the telling."""
    names = re.findall(r"'([\w]+)'", deed) + re.findall(r"([A-ZÀ-Ý][a-zß-ÿ]+ [A-ZÀ-Ý][a-zß-ÿ]+)(?=, | the | has )", deed)
    return {w.lower() for n in names for w in re.findall(r"[^\W\d_]+", n) if w.lower() not in ("the", "miner")}


def telling(model, name, facts, before, people=()):
    """The season in words, or None. A death is said plainly by code, on its own; the model tells the rest."""
    deaths = [f.replace(" has been ", " was ") for f in facts if dwarf_death(f)]
    rest = [f for f in facts if not dwarf_death(f)]
    story = told(model, name, rest, before, [p for p in people if not any(p.split(",")[0] in f for f in deaths)]) \
        if model and len(rest) > 1 else None
    if rest and not story:
        if not deaths:
            return None
        story = "\n".join(f"- {f}" for f in rest)
    return "\n\n".join(filter(None, [" ".join(deaths), story])) or ("" if facts else "A quiet season.")


def spelled(text, facts):
    """The telling with a name's slip of an accent or letter put back as the deed spells it."""
    names = {w for f in facts for w in re.findall(r"[^\W\d_]{4,}", f) if w[0].isupper()}
    known = {n.lower(): n for n in names}

    def right(m):
        word = m[0]
        if not word[0].isupper() or word.isascii() and word.lower() in ORDINARY or word.lower() in known:
            return word
        near = difflib.get_close_matches(word.lower(), known, n=1, cutoff=0.85)
        return known[near[0]] if near else word

    return re.sub(r"[^\W\d_]{4,}", right, text)


def told(model, name, facts, before, people=()):
    """The season's tale, or None if the model would not keep to the facts."""
    prompt = (
        "You are a storyteller who tells what happened at a dwarf fortress called Egenber. Tell these deeds as "
        "a short, lively story in plain everyday words, one or two short paragraphs, in the order given. You may "
        "add a touch of feeling or a dry bit of humour (never about a death). No "
        "grand or old-fashioned language, no greeting, no speeches, no scenery. Add no events, deaths, names, "
        "numbers or reasons, and never say that one deed caused another. Keep every name, written as the deed writes it, and how anyone died. "
        "Do not just repeat the deeds: tell them as to a friend, warm about good news and wry about bad luck. "
        "The tone wanted, shown on deeds that are not yours: for 'A cat has had kittens. The roof leaked.' you "
        "might write 'There was good news in a basket: the cat had kittens. The roof, less helpfully, leaked.' "
        "A kea is a thieving mountain parrot. Each deed stands alone: a creature or dwarf in one is not to be "
        "taken for the one in another.\n\n"
        + ("What is known of some of the dwarves. These are not deeds: use only what fits the deeds, and invent "
           "nothing from them.\n" + "".join(f"- {p}\n" for p in people) + "\n" if people else "")
        + f"The deeds of {name}:\n" + "\n".join(f"- {f}" for f in facts) + "\n\nThe record:")
    allowed = {w.lower() for w in re.findall(r"\d+|[^\W\d_]+", prompt + " " + " ".join(SEASONS))} | {"i"}
    dead = any(dwarf_death(f) for f in facts)
    for _ in range(2):
        request = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            json.dumps({"model": model, "prompt": prompt, "stream": False, "think": False, "keep_alive": "5m",
                        "options": {"temperature": 0.6, "num_thread": 8, "num_ctx": 8192,
                                    "num_predict": 500}}).encode(),
            {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=1800) as response:
                text = spelled(json.load(response)["response"].strip(), facts)
        except (OSError, ValueError, KeyError):
            return None
        # a capital inside a sentence is a name; numbers must be the record's own
        # an ordinary word given a capital (Hunger, the Thief) is not a name
        names = {w.lower() for w in re.findall(r"(?<=[\w,;] )([^\W\d_]+)", text) if w[0].isupper()}
        counted = set(re.findall(r"[a-z]+", text.lower())) & NUMBER_WORDS
        wrong = (names - ORDINARY | counted | set(re.findall(r"\d+", text))) - allowed
        for lost in {w for f in facts for w in proper(f)} - {w.lower() for w in re.findall(r"[^\W\d_]+", text)}:
            wrong.add(f"no {lost}")
        for cause in ("dehydrat|thirst", "starv", "drown", "bled|bleed"):
            if any(re.search(cause, f, re.I) for f in facts if dwarf_death(f)) and not re.search(cause, text, re.I):
                wrong.add("no cause of death")
        if not dead and re.search(r"\b(died|dies|death of|slain|perish\w*|killed|succumbed|corpse)\b",
                                  about_dwarves(text, facts), re.I):
            wrong.add("a death")
        if UNEARTHLY.search(text) and not any(UNEARTHLY.search(f) or "risen" in f for f in facts):
            wrong.add("a haunting")
        if text and not wrong and not clean.bad(text):
            return text if text[-1] in ".!?\"'" else text[:text.rfind(".") + 1]
        print(f"({name} told again: it brought in {sorted(wrong)})", flush=True)
    return None


def tell(number, said, quotes, model, year=None, tick=lambda: None, extra=(), chosen=None):
    """quotes: [(day, the overseer's own words)]. extra: [(day, deed)] the game does not announce."""
    all_deeds = sorted(also(deeds(said), extra), key=lambda e: e[0])
    all_deeds = [(d, f) for d, f in all_deeds if not year or (year - 1) * 336 <= d < year * 336]
    lines = [f"# The Saga of Egenber: Fort {number}" + (f", Year {year}" if year else ""), "",
             "*Told by the model. The record under each telling is what happened.*", ""]
    people = folk()
    if people and all_deeds:
        lines += ["## The dwarves", ""] + [f"- {p}" for p in cast(people, [f for _, f in all_deeds], 10)] + [""]
    before, chosen = "", chosen or {}
    for s in sorted({season(d) for d, _ in all_deeds} | set(chosen)):
        tick()
        name = "the return of spring" if year and s == year * 4 else f"{SEASONS[s % 4]} of year {s // 4 + 1}"
        facts = [f for d, f in all_deeds if season(d) == s]
        room = max(0, 30 - sum(map(dwarf_death, facts)))  # every death is told, however full the season
        facts = first_things(facts)
        others = [f for f in facts if not dwarf_death(f)][:room]
        facts = [f for f in facts if dwarf_death(f) or f in others]
        tale = telling(model, name, facts, before, cast(people, facts, 6))
        lines += [f"## {name[0].upper() + name[1:]}", "", tale if tale is not None else "\n".join(f"- {f}" for f in facts), ""]
        if s in chosen:
            lines += ["**What the overseer decided**", "", *chosen[s], ""]
        for day, thought in quotes:
            if season(day) == s:
                lines += [f"*The overseer, on day {day}:*", f"> {' '.join(thought.split())}", ""]
        if tale and facts:
            lines += ["<details><summary>The record</summary>", ""] + [f"- {f}" for f in facts] + ["", "</details>", ""]
        before = facts[-1] if facts else before
        print(tale or "\n".join(facts), flush=True)
    return "\n".join(lines)
