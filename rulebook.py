"""The rulebook: what the overseer has taught itself. It starts empty and only the model writes in it.

procedure   steps it takes in a new fort, in order
rules       "when STAT is below/above N, do ACTION"
We supply the form and the words it can use. Which ones, in what order and at what numbers is its own.
"""
import json
import pathlib

PATH = pathlib.Path(__file__).resolve().parent / "runs" / "overseer" / "rulebook.json"

# every action it may write down, whether or not it is possible at the moment
ACTIONS = (
    [f"dig {size} {depth}" for size in (3, 5, 7) for depth in (0, -1, -2)]
    + [f"workshop {kind}" for kind in ("carpenter", "still", "kitchen", "mason")]
    + [f"make {good}" for good in ("bed", "table", "chair", "door", "barrel", "drink", "meal")]
    + [f"put {good} {place}" for good in ("bed", "table", "chair", "door") for place in ("room", "outdoors")]
    + ["farm room", "farm outdoors", "gather", "chop"]
)
STATS = ["drink", "food", "logs", "seeds", "empty barrels", "beds", "thirsty", "hungry", "idle",
         "population", "dead", "threats", "unhappy", "day"]
MAX_STEPS, MAX_RULES = 12, 8
COOLDOWN = 2  # turns before the same rule may fire again


def key(cmd):
    """The name of an offered action, as written in the book. Room numbers differ between forts."""
    verb = cmd[0]
    if verb == "farm":
        return "farm outdoors" if str(cmd[1]) == "0" else "farm room"
    if verb == "put":
        return f"put {cmd[1]} {'outdoors' if str(cmd[2]) == '0' else 'room'}"
    return " ".join(str(part) for part in cmd)


def describe(action):
    words = action.split()
    if words[0] == "dig":
        level = "at ground level" if words[2] == "0" else f"{-int(words[2])} down"
        return f"dig {words[1]}x{words[1]} {level}"
    return action


def empty():
    return {"version": 0, "procedure": [], "rules": [], "thoughts": [], "forts": []}


def load(path=PATH):
    return json.loads(path.read_text()) if path.exists() else empty()


def save(book, path=PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(book, indent=1, ensure_ascii=False) + "\n")


def text(book):
    steps = [f"  {i}. {describe(a)}" for i, a in enumerate(book["procedure"], 1)]
    rules = [f"  when {r['stat']} is {r['is']} {r['number']}: {describe(r['do'])}" for r in book["rules"]]
    return ["Procedure for a new fort:", *(steps or ["  (empty)"]), "Standing rules:", *(rules or ["  (empty)"])]


def schema():
    return {"type": "object", "required": ["thought", "procedure", "rules"], "properties": {
        "thought": {"type": "string", "maxLength": 300},
        "procedure": {"type": "array", "maxItems": MAX_STEPS, "items": {"type": "string", "enum": ACTIONS}},
        "rules": {"type": "array", "maxItems": MAX_RULES, "items": {
            "type": "object", "required": ["stat", "is", "number", "do"], "properties": {
                "stat": {"type": "string", "enum": STATS},
                "is": {"type": "string", "enum": ["below", "above"]},
                "number": {"type": "integer"},
                "do": {"type": "string", "enum": ACTIONS}}}}}}


def rewrite(book, answer, why, fort_number, day):
    """Replace the book with the model's new one, keeping a history of every version."""
    procedure = [a for a in answer.get("procedure", []) if a in ACTIONS][:MAX_STEPS]
    rules = [{k: r[k] for k in ("stat", "is", "number", "do")} for r in answer.get("rules", [])
             if r.get("stat") in STATS and r.get("do") in ACTIONS][:MAX_RULES]
    book["version"] += 1
    book["procedure"], book["rules"] = procedure, rules
    book["thoughts"].append({"version": book["version"], "fort": fort_number, "day": day, "after": why,
                             "thought": str(answer.get("thought", "")).strip(),
                             "procedure": procedure, "rules": rules})


def triggered(book, stats, options, fired, turn):
    """Rules whose condition holds and whose action is possible: [(rule, option)]."""
    available = {key(o["cmd"]): o for o in options}
    found = []
    for rule in book["rules"]:
        value, name = stats[rule["stat"]], json.dumps(rule, sort_keys=True)
        holds = value < rule["number"] if rule["is"] == "below" else value > rule["number"]
        if holds and rule["do"] in available and turn - fired.get(name, -COOLDOWN) >= COOLDOWN:
            fired[name] = turn
            found.append((rule, available[rule["do"]]))
    return found


def next_step(book, history, options):
    """The first procedure step this fort has not done yet: (action, option or None if not possible now).

    history counts what has been done by anyone, so a rewritten book carries on where the fort is."""
    left = dict(history)
    for action in book["procedure"]:
        if left.get(action, 0) > 0:
            left[action] -= 1
            continue
        return action, next((o for o in options if key(o["cmd"]) == action), None)
    return None, None
