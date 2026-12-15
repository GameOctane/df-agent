"""What its repeated orders have been followed by: plain numbers from the game, no verdict, no advice.

For the overseer's prompt. An order made three times or more is shown with how often, since which day,
and (only where the game's own words name the same thing) how a count has moved since the first one:

  make wooden chair: ordered 10 times since day 56. thrones not yet placed 0 -> 7. 7 dwarves: was annoyed
  at the lack of chairs (0 on day 56).

Two numbers are paired with an order, and only these:
  - the stock the order's own noun names: "chair" -> the Stocks screen's "Thrones", "bucket" -> "Buckets"
    (the same words the journal uses, see names.lua), and
  - the sentences of the Thoughts tabs (the "Living conditions" line it is shown) that contain that noun.
A standing rule is paired with the stat it is written about, and nothing else.

Nothing here is a model call. The tallies live in the checkpoint beside the journal, so a restart keeps them;
a fort saved before this existed is rebuilt from its log (rebuild()).
"""
import json
import re

import rulebook

SHOWN_FROM = 3   # orders before it is worth a line
RECENT = 28      # days: an order not made for longer is not shown (a rule on hold always is)
MOST = 3         # lines in the prompt, at most

# the noun in an order's name -> the Stocks screen's own heading for it (names.lua), as the journal says it
NOUN_STOCK = {"chair": "thrones", "throne": "thrones", "bed": "beds", "table": "tables", "door": "doors",
              "bucket": "buckets"}
LIVING = "Living conditions, in the words of their Thoughts tabs: "


def noun_of(text):
    """The item an order makes, by the game's name for it in the order's own text, or ""."""
    if not text.startswith("make "):
        return ""
    last = text.split(" (")[0].split()[-1]
    return last if last in NOUN_STOCK else ""


def living(situation):
    """{sentence: dwarves} from the 'Living conditions' line the prompt shows, e.g. {'was annoyed at the lack
    of chairs': 7}."""
    for line in situation or []:
        if line.startswith(LIVING):
            body = line[len(LIVING):].rstrip(".")
            found = {}
            for part in re.split(r"; (?=\d+ dwarves?: )", body):
                match = re.fullmatch(r"(\d+) dwarves?: (.+)", part)
                if match:
                    found[match[2]] = int(match[1])
            return found
    return {}


def naming(noun, sentences):
    """The sentences that name this noun, as the tab writes them."""
    return {s: n for s, n in sentences.items() if re.search(rf"\b{noun}s?\b", s)}


# --- the tallies ---------------------------------------------------------------------------

def ordered(orders, text, day, look):
    """An accepted order. look: the game as it was when it was given (stocks, situation)."""
    entry = orders.get(text)
    if entry is None:
        noun = noun_of(text)
        entry = orders[text] = {"n": 0, "day": day, "last": day}
        if noun:
            stock = NOUN_STOCK[noun]
            entry["stock"] = look["stocks"].get(stock)
            entry["said"] = naming(noun, living(look.get("situation")))
    entry["n"] += 1
    entry["last"] = day
    noun = noun_of(text)
    if noun and entry.get("stock") is None and look["stocks"].get(NOUN_STOCK[noun]) is not None:
        # not counted when it was first ordered (an older look): from here on
        entry["stock"], entry["counted"] = look["stocks"][NOUN_STOCK[noun]], day


def dwarves(n):
    return f"{n} dwarf" if n == 1 else f"{n} dwarves"


def order_line(text, entry, look):
    noun = noun_of(text)
    if not noun or entry["n"] < SHOWN_FROM:
        return ""
    stock = NOUN_STOCK[noun]
    now = look["stocks"].get(stock)
    line = f"{text}: ordered {entry['n']} times since day {entry['day']}."
    if now is not None:
        was = entry.get("stock")
        line += f" {rulebook.said(stock)} {now}." if was is None else f" {rulebook.said(stock)} {was} -> {now}"
        if was is not None:
            line += f" (first counted day {entry['counted']})." if entry.get("counted") else "."
    now_said = naming(noun, living(look.get("situation")))
    first = entry.get("said") or {}
    shown = [s for s in dict.fromkeys([*now_said, *first]) if now_said.get(s, 0) or first.get(s, 0)]
    for sentence in shown[:2]:
        line += f" {dwarves(now_said.get(sentence, 0))}: {sentence}"
        line += f" ({first[sentence]} on day {entry['day']})." if sentence in first else "."
    return line


def rule_line(rule, entry, stats, option_text):
    if entry["n"] < SHOWN_FROM:
        return ""
    stat = rule["stat"]
    line = (f"rule when {rulebook.said(stat)} is {rule['is']} {rule['number']}, {option_text}: "
            f"acted {entry['n']} times since day {entry['day']}. "
            + (f"{rulebook.said(stat)} {entry['from']} -> {stats[stat]}." if entry.get("from") is not None
               else f"{rulebook.said(stat)} {stats[stat]}."))
    if rulebook.held(rule, entry, stats[stat], stats):
        line += " It is on hold."
    return line


# --- a procedure step is held like a rule -------------------------------------------------------
# Its run is kept in the same tally as the rules' (under "step <action>"), and its stat is the stock its order's
# own noun names (as for the lines above). A step with no such stock is never held.

def step_stat(option):
    noun = noun_of(option["text"])
    return NOUN_STOCK[noun] if noun else None


def step_held(tally, option, stocks):
    """Whether this step has run HOLD_AFTER times with its stock no better than at the start of the run. A step
    whose stock has got better starts afresh (rulebook.picked clears it if the model orders the same)."""
    stat, key = step_stat(option), "step " + rulebook.key(option["cmd"])
    entry = tally.get(key)
    if not entry or stat is None or stocks.get(stat) is None or entry.get("from") is None:
        return False
    if entry["n"] >= rulebook.HOLD_AFTER and rulebook.improved({"is": "below"}, stocks[stat], entry["from"]):
        del tally[key]
        return False
    return rulebook.held({"is": "below"}, entry, stocks[stat])


def step_ran(tally, option, stocks, day):
    """The step's order was accepted. stocks: the game just before it."""
    stat = step_stat(option)
    if stat is None:
        return
    entry = tally.setdefault("step " + rulebook.key(option["cmd"]),
                             {"n": 0, "day": day, "from": stocks.get(stat), "last": day})
    entry["n"] += 1
    entry["last"] = day


def lines(look, orders, tally, rules, stats, day):
    """What to show this turn: at most MOST lines, a rule on hold first, then the latest orders."""
    found = []  # (sort key, text)
    texts = {rulebook.key(o["cmd"]): o["text"] for o in look.get("options", [])}  # as the menus word them
    for rule in rules:
        entry = tally.get(rulebook.name(rule))
        if not entry or entry["n"] < SHOWN_FROM:
            continue
        held = rulebook.held(rule, entry, stats[rule["stat"]], stats)
        if held or day - entry["last"] <= RECENT:
            text = texts.get(rule["do"]) or rulebook.describe(rule["do"])
            found.append(((not held, -entry["last"]), rule_line(rule, entry, stats, text)))
    for text, entry in orders.items():
        if day - entry["last"] <= RECENT:
            line = order_line(text, entry, look)
            if line:
                found.append(((True, -entry["last"]), line))
    return [text for _, text in sorted(found, key=lambda f: f[0])[:MOST] if text]


# --- a fort saved before this: rebuild from its log ------------------------------------------

STOCK_WORDS = {"drink": "drink", "meals": "meals", "raw food": "raw food", "food besides prepared meals": "raw food", "logs": "logs", "seeds": "seeds",
               "empty barrels": "empty barrels", "beds": "beds", "tables": "tables", "thrones": "thrones",
               "chairs": "thrones", "doors": "doors", "buckets": "buckets"}
CHANGE = re.compile(r"(?:^|; )(" + "|".join(sorted(STOCK_WORDS, key=len, reverse=True))
                    + r")(?: not yet placed)? (\d+)->(\d+)")


LOGGED = {"drink", "meals", "raw food", "logs", "seeds", "empty barrels", "beds", "tables", "thrones", "doors"}


def timeline(rows):
    """Resuming from a save replays some days, and the log keeps both tellings: keep the later one."""
    kept = []
    for row in rows:
        while kept and kept[-1].get("day", 0) > row.get("day", 0):
            kept.pop()
        kept.append(row)
    return kept


def stat_values(stocks):
    """What a rule's stat was, for those a log can tell."""
    got = {k: stocks[k] for k in ("drink", "logs", "seeds", "empty barrels", "beds") if k in stocks}
    if "meals" in stocks and "raw food" in stocks:
        got["food"] = stocks["meals"] + stocks["raw food"]
    return got


def rebuild(rows, rules, now):
    """(orders, tally) as they would be had they been kept all along. Only what the log can say: the stocks
    from its 'changed' lines (now: the stocks as they are now, for those that never changed), no Thoughts tabs."""
    rows = timeline(rows)
    first_old = {}
    for row in rows:
        for name, old, new in CHANGE.findall(row.get("changed", "")):
            first_old.setdefault(STOCK_WORDS[name], int(old))
    stocks = {k: first_old.get(k, v) for k, v in now.items() if k in LOGGED}
    orders, tally = {}, {}
    by_why = {f"{r['stat']} {r['is']} {r['number']}": r for r in rules}
    for row in rows:
        day = row.get("day", 0)
        action = row.get("action")
        if action and row.get("ok"):
            entry = orders.get(action)
            if entry is None:
                entry = orders[action] = {"n": 0, "day": day, "last": day}
                noun = noun_of(action)
                if noun:
                    entry["stock"] = stocks.get(NOUN_STOCK[noun])
            entry["n"] += 1
            entry["last"] = day
            rule = by_why.get(row.get("why", "")) if row.get("who") == "rule" else None
            if rule:
                mine = tally.setdefault(rulebook.name(rule), {"n": 0, "day": day, "last": day,
                                                              "from": stat_values(stocks).get(rule["stat"])})
                mine["n"] += 1
                mine["last"] = day
        if "changed" in row:
            for name, old, new in CHANGE.findall(row["changed"]):
                stocks[STOCK_WORDS[name]] = int(new)
            values = stat_values(stocks)
            for rule in rules:  # the rule's condition no longer holds: its run is over
                if rule["stat"] in values and not rulebook.holds(rule, values[rule["stat"]]):
                    tally.pop(rulebook.name(rule), None)
    return orders, tally
