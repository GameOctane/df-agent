#!/usr/bin/env python3
"""Offline checks for outcomes.py and the rule hold: replays a copy of a live run's log.

Usage: ./test_outcomes.py DIR     DIR holds copies of log.jsonl's folder (2*/), rulebook.json, stocks.json
No game and no model. Prints what the model would be shown, and asserts the rest.
"""
import copy
import glob
import json
import pathlib
import re
import sys

import outcomes
import overseer
import rulebook

LIVING = ("Living conditions, in the words of their Thoughts tabs: 7 dwarves: was annoyed at the lack of chairs; "
          "5 dwarves: was annoyed after sleeping in the grass.")
OPTIONS = [{"cmd": ["make", "carpenters", "make_wooden_bucket"], "text": "make wooden bucket", "menu": []},
           {"cmd": ["make", "carpenters", "make_wooden_chair"], "text": "make wooden chair", "menu": []},
           {"cmd": ["gather"], "text": "gather plants from 20 shrubs", "menu": []}]


def load(folder):
    folder = pathlib.Path(folder)
    rows = [json.loads(x) for x in glob.glob(str(folder / "2*/log.jsonl"))[0:1]
            for x in pathlib.Path(x).read_text().splitlines() if x.endswith("}")]
    return rows, json.loads((folder / "rulebook.json").read_text()), json.loads((folder / "stocks.json").read_text())


def chain(rows, final, upto):
    """The stocks as they were after the turn of day `upto`."""
    first_old = {}
    for row in outcomes.timeline(rows):
        for name, old, new in outcomes.CHANGE.findall(row.get("changed", "")):
            first_old.setdefault(outcomes.STOCK_WORDS[name], int(old))
    stocks = {k: first_old.get(k, v) for k, v in final.items()}
    for row in outcomes.timeline(rows):
        if row.get("day", 0) > upto:
            break
        for name, old, new in outcomes.CHANGE.findall(row.get("changed", "")):
            stocks[outcomes.STOCK_WORDS[name]] = int(new)
    return stocks


def stats(stocks):
    return {**outcomes.stat_values(stocks), "thirsty": 0, "hungry": 0, "idle": 0, "population": 9, "dead": 0,
            "threats": 0, "unhappy": 0, "day": 0}


def at(rows, book, final, day, living=LIVING):
    """What the model is shown about repeated orders on its turn at `day` (rows before it)."""
    before = [r for r in rows if r.get("day", 0) < day]
    stocks = chain(rows, final, day - 1)
    orders, runs = outcomes.rebuild(before, book["rules"], stocks)
    look = {"stocks": stocks, "situation": [living] if living else [], "options": OPTIONS}
    return outcomes.lines(look, orders, runs, book["rules"], stats(stocks), day), orders, runs, look


def main():
    rows, book, final = load(sys.argv[1])
    print(f"log: {len(rows)} rows; rules: {book['rules']}")

    # --- the game's own words -------------------------------------------------------------------
    names = pathlib.Path("scripts/names.lua").read_text()
    assert "CHAIR = 'Thrones'" in names and "BUCKET = 'Buckets'" in names and "BED = 'Beds'" in names
    assert "TABLE = 'Tables'" in names and "DOOR = 'Doors'" in names
    assert outcomes.NOUN_STOCK["chair"] == "thrones" and outcomes.NOUN_STOCK["bucket"] == "buckets"
    assert rulebook.said("thrones") == "thrones not yet placed"  # as the journal says it

    # --- chairs, day 126: its turn after the day-112 orders -------------------------------------
    shown, orders, runs, look = at(rows, book, final, 126)
    print("\n== day 126, chairs ==")
    print("\n".join(shown))
    chair = [s for s in shown if s.startswith("make wooden chair")]
    assert chair and "ordered 10 times since day 56." in chair[0], shown
    assert "thrones not yet placed 0 -> 6." in chair[0], chair
    assert "7 dwarves: was annoyed at the lack of chairs." in chair[0]
    assert "sleeping in the grass" not in chair[0]  # the game's sentence does not name a chair
    assert not any("make wooden table" in s for s in shown)  # 1 order: nothing to say
    # the same, with the first look's Thoughts known
    orders["make wooden chair"]["said"] = {"was annoyed at the lack of chairs": 3}
    line = outcomes.order_line("make wooden chair", orders["make wooden chair"], look)
    print(line)
    assert "7 dwarves: was annoyed at the lack of chairs (3 on day 56)." in line
    # an order with no item the stocks name gets no numbers at all
    assert outcomes.order_line("gather plants from 20 shrubs", {"n": 9, "day": 1, "last": 1}, look) == ""
    assert not any("gather" in s for s in shown)

    # --- buckets: the rule and the procedure, day 252-337 ---------------------------------------
    for day in (252, 294, 337):
        shown, orders, runs, look = at(rows, book, final, day, living="")
        print(f"\n== day {day}, buckets ==")
        print("\n".join(shown) or "(nothing)")
        for s in shown:
            assert "drink" not in s or s.startswith("rule when drink"), s  # drink paired with the rule only
    bucket = orders["make wooden bucket"]
    assert bucket["n"] >= 13, bucket
    assert not any(s.startswith("make wooden bucket") and "dwarves" in s for s in shown)

    # --- the hold, replayed over the log's own numbers -------------------------------------------
    print("\n== the rules over the log's stocks, as the new code would run them ==")
    rules = book["rules"]
    fired, run, turn, held_at, acts = {}, {}, 0, {}, {}
    days = sorted({r["day"] for r in outcomes.timeline(rows) if "changed" in r})
    for day in days:
        turn += 1
        s = stats(chain(rows, final, day - 1))
        for rule, option in rulebook.triggered(book, s, OPTIONS, fired, turn, run):
            rulebook.acted(run, rule, s[rule["stat"]], day)
            acts.setdefault(rulebook.name(rule), []).append(day)
        for rule in rules:
            entry = run.get(rulebook.name(rule))
            if entry and rulebook.held(rule, entry, s[rule["stat"]]):
                held_at.setdefault(rulebook.name(rule), day)
    for rule in rules:
        n = rulebook.name(rule)
        print(f"  {rule['stat']} {rule['is']} {rule['number']}: {rule['do']}: acted on days {acts.get(n)}; "
              f"first on hold day {held_at.get(n)}")
    bucket_rule = next(r for r in rules if r["do"].endswith("make_wooden_bucket"))
    assert rulebook.name(bucket_rule) in held_at, "the bucket rule must be put on hold"
    assert len(acts[rulebook.name(bucket_rule)]) == rulebook.HOLD_AFTER
    for rule in rules:
        if rule["do"] == "gather":
            print(f"  gather rule on {rule['stat']}: on hold at {held_at.get(rulebook.name(rule))}")
    gather = next(r for r in rules if r["stat"] == "seeds")
    assert rulebook.name(gather) not in held_at, "a rule that works must not be put on hold"

    # what it would be shown with the rule on hold, and with the bucket count the new look carries
    stocks = {**chain(rows, final, 400), "buckets": 13}
    shown_orders, _ = outcomes.rebuild(rows, rules, stocks)
    shown_orders["make wooden bucket"]["stock"] = 3
    look = {"stocks": stocks, "situation": [], "options": OPTIONS}
    shown = outcomes.lines(look, shown_orders, run, rules, stats(stocks), 337)
    print("\n== buckets, rule on hold (the log's stocks, plus a bucket count) ==")
    print("\n".join(shown))
    assert ("rule when drink is below 5, make wooden bucket: acted 3 times since day 154. "
            "drink 1 -> 0. It is on hold.") in shown, shown
    order = next(x for x in shown if x.startswith("make wooden bucket: ordered"))
    assert " times since day 166. buckets 3 -> 13." in order
    assert "dwarves" not in order  # the game's Thoughts sentences never name a bucket

    # a fort whose log never counted buckets: the count starts when it first is
    cut, _ = outcomes.rebuild(rows, rules, {**chain(rows, final, 400), "buckets": 17})
    assert cut["make wooden bucket"].get("stock") is None
    outcomes.ordered(cut, "make wooden bucket", 337, {"stocks": {"buckets": 17}})
    line = outcomes.order_line("make wooden bucket", cut["make wooden bucket"],
                               {"stocks": {"buckets": 19}, "situation": []})
    print(line)
    assert line.endswith("buckets 17 -> 19 (first counted day 337)."), line

    # --- unit checks of the hold ----------------------------------------------------------------
    rule = {"stat": "drink", "is": "below", "number": 5, "do": "make carpenters make_wooden_bucket"}
    one = {"rules": [rule]}
    run, fired = {}, {}
    for i in range(rulebook.HOLD_AFTER):
        assert rulebook.triggered(one, {"drink": 0}, OPTIONS, fired, i * 2, run)
        rulebook.acted(run, rule, 0, i)
    assert not rulebook.triggered(one, {"drink": 0}, OPTIONS, fired, 20, run), "held"
    assert not rulebook.triggered(one, {"drink": 0}, OPTIONS, fired, 40, run), "still held"
    assert not rulebook.triggered(one, {"drink": -1}, OPTIONS, fired, 60, run), "worse is no better"
    saved = copy.deepcopy(run)
    assert rulebook.triggered(one, {"drink": 2}, OPTIONS, fired, 80, saved), "its stat is better: it acts again"
    assert not saved or saved.get(rulebook.name(rule)) is None
    saved = copy.deepcopy(run)
    rulebook.triggered(one, {"drink": 9}, OPTIONS, fired, 80, saved)
    assert not saved, "the condition stopped holding: afresh"
    saved = copy.deepcopy(run)
    rulebook.picked(one, saved, "make carpenters make_wooden_bucket")
    assert rulebook.triggered(one, {"drink": 0}, OPTIONS, fired, 100, saved), "the model chose it: it acts again"
    above = {"stat": "thirsty", "is": "above", "number": 0, "do": "gather"}
    assert rulebook.improved(above, 1, 3) and not rulebook.improved(above, 3, 3)

    # --- a procedure step is held the same way -------------------------------------------------
    step = OPTIONS[0]
    assert rulebook.HOLD_AFTER == 3
    runs = {}
    for i in range(3):
        assert not outcomes.step_held(runs, step, {"buckets": 0}), "not yet"
        outcomes.step_ran(runs, step, {"buckets": 0}, i)
    assert outcomes.step_held(runs, step, {"buckets": 0}), "3 runs, no better: held"
    assert outcomes.step_held(runs, step, {"buckets": -1}), "worse is no better"
    other = copy.deepcopy(runs)
    assert not outcomes.step_held(other, step, {"buckets": 2}) and not other, "better: afresh"
    other = copy.deepcopy(runs)
    rulebook.picked({"rules": []}, other, rulebook.key(step["cmd"]))
    assert not outcomes.step_held(other, step, {"buckets": 0}), "the model chose it: afresh"
    two = {}
    for i in range(2):
        outcomes.step_ran(two, step, {"buckets": 0}, i)
    assert not outcomes.step_held(two, step, {"buckets": 0}), "only two runs"
    gather = OPTIONS[2]  # no stock names it: never held
    for i in range(9):
        outcomes.step_ran(runs, gather, {"buckets": 0}, i)
    assert not outcomes.step_held(runs, gather, {"buckets": 0})
    assert not outcomes.step_held({}, step, {})

    # --- the procedure: the same step at most three times in a row ------------------------------
    assert rulebook.capped(["a"] * 30) == ["a"] * 3
    assert rulebook.capped(["a", "a", "a", "b", "a", "a", "a", "a"]) == ["a", "a", "a", "b", "a", "a", "a"]
    copy_path = pathlib.Path(sys.argv[1]) / "rulebook.json"
    loaded = rulebook.load(copy_path)
    print(f"\nlive procedure on load: {len(json.loads(copy_path.read_text())['procedure'])} steps -> "
          f"{len(loaded['procedure'])}: {loaded['procedure']}")
    assert loaded["procedure"].count("make carpenters make_wooden_bucket") == 3
    book2 = rulebook.empty()
    rulebook.rewrite(book2, {"add_steps": [{"at": 0, "do": "a"}] * 6}, "x", 1, 1, ["a"])
    assert book2["procedure"] == ["a"] * 3

    # --- the prompt itself ----------------------------------------------------------------------
    shown, orders, runs, look = at(rows, book, final, 126)
    seen = {**look, "buildings": {}, "rooms": [], "farms": [], "map": "", "counts": {}, "cancelled": "",
            "thirsty": 0, "hungry": 0, "named": {}}
    snap = {"population": 9, "idle": 0, "dead": [], "unhappy": 0, "threats": [], "jobs": {}}
    args = (seen, snap, ["day 112: ordered make wooden chair -> nothing changed"], [], 126)
    plain = overseer.prompt_for(*args, listed=["do nothing and wait"])
    with_record = overseer.prompt_for(*args, listed=["do nothing and wait"], record=shown)
    added = len(with_record) - len(plain)
    print(f"\nprompt with the record, chair case (the new block only):\n"
          + with_record[with_record.index("Repeated orders"):].split("\n\n")[0])
    print(f"added: {added} characters, about {added / 4:.0f} tokens (chars/4)")
    assert plain == overseer.prompt_for(*args, listed=["do nothing and wait"], record=[])
    assert "Repeated orders" not in plain
    print("\nall checks passed")


if __name__ == "__main__":
    main()
