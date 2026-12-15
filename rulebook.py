"""The rulebook: what the overseer has taught itself. It starts empty and only the model writes in it.

procedure   steps it takes in a new fort, in order
rules       "when STAT is below/above N, do ACTION"
We supply the form; the words are the game's own menus. Which ones, in what order and at what numbers is its own.
"""
import json
import pathlib

PATH = pathlib.Path(__file__).resolve().parent / "runs" / "overseer" / "rulebook.json"

STATS = ["drink", "food", "meals", "logs", "seeds", "empty barrels", "beds", "thirsty", "hungry", "idle",
         "population", "dead", "threats", "unhappy", "day"]
# stats whose short name could mislead: what is really counted
MEANS = {"beds": "beds not yet placed", "unhappy": "dwarves whose mood is Miserable or Unhappy"}
# what the rethink is told a stat means: these are the numbers rules may watch
RULE_NOTES = {**MEANS, "food": "prepared meals and every other kind of food", "meals": "prepared meals only"}
UNPLACED = {"thrones": "thrones not yet placed", "tables": "tables not yet placed", "doors": "doors not yet placed"}


def said(stat):
    """A count's name as the overseer reads it."""
    return {**MEANS, **UNPLACED, "raw food": "food besides prepared meals"}.get(stat, stat)


SKIP_AFTER = 4  # turns a step may be impossible before the steps after it carry on without it
MAX_STEPS, MAX_RULES = 200, 100  # how big the book may grow
ADD_STEPS, ADD_RULES = 15, 10    # how much one rethink may add
COOLDOWN = 2  # turns before the same rule may fire again
SAME_STEPS = 3  # the same step may stand this many times in a row in the procedure; more are dropped
# A rule (or a procedure step, outcomes.step_held) that has acted this many times with its stat no better than
# when it began is put on hold: a rule fires at most every COOLDOWN turns, so three firings are six turns (84 days
# at the usual 14) of trying. The outcome record (outcomes.py) is shown from the same three.
HOLD_AFTER = 3


def capped(steps, limit=SAME_STEPS):
    """The procedure with no step more than `limit` times in a row. Extra repeats are dropped silently."""
    kept = []
    for step in steps:
        if kept[-limit:] != [step] * limit:
            kept.append(step)
    return kept


def key(cmd):
    """The name of an offered action, as written in the book. Room numbers differ between forts."""
    verb = cmd[0]
    if verb in ("location", "guildhall"):
        return f"{verb} {cmd[1]} {'outdoors' if str(cmd[2]) == '0' else 'room'}"
    if verb == "burrow":
        return verb
    if verb == "memorial":  # for whoever has none yet
        return verb
    if verb in ("farm", "smooth", "engrave"):
        return f"{verb} {'outdoors' if str(cmd[1]) == '0' else 'room'}"
    if verb in ("build", "zone", "stockpile"):
        return f"{verb} {cmd[1]} {'outdoors' if str(cmd[2]) == '0' else 'room'}"
    return " ".join(str(part) for part in cmd)


def describe(action):
    words = action.split()
    if words[0] == "dig":
        level = "at ground level" if words[2] == "0" else f"{-int(words[2])} down"
        return f"dig {words[1]}x{words[1]} {level}"
    return action.replace("_", " ")


# Tasks written down before the menus took the game's own words, so a book kept from then still works
_RENAMED = {
    "carpenters": {"make_wooden_bed": "make_bed", "make_wooden_blocks": "make_four_wooden_blocks",
                   "make_wooden_display_case": "make_display_case"},
    "masons": {"construct_throne": "make_rock_throne", "construct_chest": "make_rock_coffer",
               **{f"construct_{x}": f"make_rock_{x}" for x in (
                   "armor_stand", "blocks", "cabinet", "coffin", "door", "floodgate", "grate", "hatch_cover",
                   "millstone", "quern", "slab", "statue", "table", "weapon_rack")}},
    "mechanics": {"construct_mechanisms": "make_rock_mechanisms", "construct_traction_bench": "make_traction_bench"},
    "jewelers": {f"encrust_{x}_with_gems": f"encrust_{x}_with_cut_gems" for x in ("ammo", "finished_goods", "furniture")},
    "siege": {"construct_ballista_parts": "make_ballista_parts", "construct_catapult_parts": "make_catapult_parts",
              "assemble_ballista_arrow": "assemble_wooden_ballista_arrow"},
    "leatherworks": {"construct_leather_bag": "make_leather_bag", "construct_backpack": "make_leather_backpack",
                     "construct_quiver": "make_leather_quiver", "construct_waterskin": "make_three_leather_waterskins"},
    "fishery": {"prepare_raw_fish": "prepare_a_raw_fish"},
    "loom": {"weave_plant_thread_cloth": "weave_thread_into_cloth", "weave_silk_thread_cloth": "weave_thread_into_silk",
             "weave_yarn_cloth": "weave_yarn_into_cloth", "weave_inorganic_cloth": "weave_metal_cloth"},
}
RENAMED = {f"make {kind} {old}": f"make {kind} {new}" for kind, names in _RENAMED.items() for old, new in names.items()}


def renamed(action):
    """An action's name now."""
    words = action.split()
    if words[:1] == ["make"] and len(words) == 3 and words[1] in ("smelter", "magma_smelter"):
        if words[2] == "melt_metal_object":
            return f"make {words[1]} melt_a_metal_object"
        if words[2].startswith("smelt_") and not words[2].endswith("_ore"):
            return action + "_ore"
    return RENAMED.get(action, action)


def empty():
    return {"version": 0, "procedure": [], "rules": [], "thoughts": [], "forts": []}


def load(path=PATH):
    if not path.exists():
        return empty()
    book = json.loads(path.read_text())
    book["procedure"] = capped([renamed(a) for a in book["procedure"]])
    for rule in book["rules"]:
        rule["do"] = renamed(rule["do"])
    if "tried" in book:
        book["tried"] = list(dict.fromkeys(renamed(a) for a in book["tried"]))
    return book


def save(book, path=PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(book, indent=1, ensure_ascii=False) + "\n"
    new = path.with_suffix(".new")
    new.write_text(data)
    new.replace(path)  # never leave a half-written book
    history = path.parent / "rulebook-history"
    history.mkdir(exist_ok=True)
    (history / f"v{book['version']:05d}.json").write_text(data)


def text(book):
    steps = [f"  {i}. {describe(a)}" for i, a in enumerate(book["procedure"], 1)]
    rules = [f"  {i}. when {said(r['stat'])} is {r['is']} {r['number']}: {describe(r['do'])}"
             for i, r in enumerate(book["rules"], 1)]
    return ["Procedure for a new fort:", *(steps or ["  (empty)"]), "Standing rules:", *(rules or ["  (empty)"])]


def schema(actions):
    """One rethink is a set of edits, so the book can grow far past what could be written out each time."""
    action = {"type": "string", "enum": actions}
    numbers = {"type": "array", "maxItems": 30, "items": {"type": "integer"}}
    return {"type": "object", "required": ["thought", "remove_steps", "add_steps", "remove_rules", "add_rules"],
            "properties": {
                "thought": {"type": "string", "maxLength": 300},
                "remove_steps": numbers,
                "add_steps": {"type": "array", "maxItems": ADD_STEPS, "items": {
                    "type": "object", "required": ["at", "do"],
                    "properties": {"at": {"type": "integer"}, "do": action}}},
                "remove_rules": numbers,
                "add_rules": {"type": "array", "maxItems": ADD_RULES, "items": {
                    "type": "object", "required": ["stat", "is", "number", "do"], "properties": {
                        "stat": {"type": "string", "enum": STATS},
                        "is": {"type": "string", "enum": ["below", "above"]},
                        "number": {"type": "integer"},
                        "do": action}}}}}


def rewrite(book, answer, why, fort_number, day, actions):
    """Apply the model's edits to the book, keeping a history of every version.

    Removals go by the numbers it was shown. Then each new step goes in at the number it asked for
    (0 or past the end: last)."""
    gone = set(answer.get("remove_steps", []))
    procedure = [a for i, a in enumerate(book["procedure"], 1) if i not in gone]
    for new in answer.get("add_steps", []):
        if new.get("do") in actions and len(procedure) < MAX_STEPS:
            at = new.get("at", 0)
            procedure.insert(at - 1 if 0 < at <= len(procedure) else len(procedure), new["do"])
    gone = set(answer.get("remove_rules", []))
    rules = [r for i, r in enumerate(book["rules"], 1) if i not in gone]
    for new in answer.get("add_rules", []):
        if new.get("stat") in STATS and new.get("do") in actions:
            rule = {k: new[k] for k in ("stat", "is", "number", "do")}
            if rule not in rules and len(rules) < MAX_RULES:
                rules.append(rule)
    procedure = capped(procedure)
    book["version"] += 1
    book["procedure"], book["rules"] = procedure, rules
    book["thoughts"].append({"version": book["version"], "fort": fort_number, "day": day, "after": why,
                             "thought": str(answer.get("thought", "")).strip(),
                             "procedure": procedure, "rules": rules})


def name(rule):
    return json.dumps(rule, sort_keys=True)


def holds(rule, value):
    return value < rule["number"] if rule["is"] == "below" else value > rule["number"]


def improved(rule, now, was):
    """Whether the stat has moved the way the rule wants: up for 'below', down for 'above'."""
    return now > was if rule["is"] == "below" else now < was


# What an action itself makes, where that is not the stat a rule watches: cooking makes meals, whatever the
# rule is waiting on. Such a rule is held by whether meals have come, not by the number it watches.
OWN_STOCK = {"make kitchen prepare_easy_meal": "meals", "make kitchen prepare_fine_meal": "meals",
             "make kitchen prepare_lavish_meal": "meals"}


def held(rule, entry, value, stats=None):
    """Whether this rule has acted HOLD_AFTER times and its condition still holds: a small rise (drink 0 to 1)
    does not count as the rule working, or it would build another still every time drink flickers up."""
    if entry["n"] < HOLD_AFTER or entry.get("from") is None:
        return False
    # a rule with a number is held while its condition holds; a procedure step has none, so it is held until
    # its stock is better than where its run began
    own = OWN_STOCK.get(rule.get("do"))
    if own and stats and entry.get("own_from") is not None and own in stats:
        return holds(rule, value) and not improved({"is": "below"}, stats[own], entry["own_from"])
    return holds(rule, value) if "number" in rule else not improved(rule, value, entry["from"])


def triggered(book, stats, options, fired, turn, tally=None):
    """Rules whose condition holds and whose action is possible: [(rule, option)].

    tally, if given, is each rule's run of firings ({n, day, from, last}; acted() writes it). A rule whose
    condition stops holding starts afresh. One that has fired HOLD_AFTER times and whose condition still holds
    does not fire: the model is asked instead. It acts again when its condition has stopped holding (the stat
    reached the rule's number) or the model chooses the action itself (picked())."""
    available = {key(o["cmd"]): o for o in options if not o.get("needs")}
    found = []
    for rule in book["rules"]:
        value, id_ = stats[rule["stat"]], name(rule)
        holding = holds(rule, value)
        if tally is not None and id_ in tally:
            if not holding or tally[id_].get("from") is None:
                del tally[id_]
            elif held(rule, tally[id_], value, stats):
                continue
        if holding and rule["do"] in available and turn - fired.get(id_, -COOLDOWN) >= COOLDOWN:
            fired[id_] = turn
            found.append((rule, available[rule["do"]]))
    return found


def acted(tally, rule, value, day, stats=None):
    """A rule's order was accepted. value: its stat just before; stats: all of them, for the stock it makes."""
    entry = tally.setdefault(name(rule), {"n": 0, "day": day, "from": value, "last": day})
    own = OWN_STOCK.get(rule.get("do"))
    if own and stats and own in stats and "own_from" not in entry:
        entry["own_from"] = stats[own]
    entry["n"] += 1
    entry["last"] = day


def picked(book, tally, action):
    """The model chose this action itself: the rules that do it, and a procedure step of it, start afresh."""
    for rule in book["rules"]:
        if rule["do"] == action:
            tally.pop(name(rule), None)
    tally.pop(f"step {action}", None)  # and a procedure step on hold (outcomes.step_held)


def next_step(book, history, options, skipped=()):
    """The first procedure step this fort has not done yet: (action, option or None if not possible now).

    history counts what has been done by anyone, so a rewritten book carries on where the fort is. A step in
    `skipped` (it was not possible for SKIP_AFTER turns) is passed over while it is still not possible, so one
    step that cannot be done does not hold up all the rest; it is taken as soon as it can be."""
    left = dict(history)
    for action in book["procedure"]:
        if left.get(action, 0) > 0:
            left[action] -= 1
            continue
        option = next((o for o in options if key(o["cmd"]) == action and not o.get("needs")), None)
        if option is None and action in skipped:
            continue
        return action, option
    return None, None
