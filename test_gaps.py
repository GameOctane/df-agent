"""The five gaps: a blocked step is skipped, meals are a stat and cooking is held by meals, rethinks are not lessons,
a note to yourself is kept and shown, and crops say how many seeds there are."""
import overseer
import rulebook


def opt(action):
    return {"cmd": action.split(), "text": action, "menu": []}


def main():
    # A: the step that cannot be done does not hold up the rest
    book = {"procedure": ["build well room", "make kitchen prepare_easy_meal", "build kitchen room"]}
    options = [opt("make kitchen prepare_easy_meal")]
    assert rulebook.next_step(book, {}, options) == ("build well room", None), "waits for it by default"
    action, option = rulebook.next_step(book, {}, options, skipped={"build well room"})
    assert action == "make kitchen prepare_easy_meal" and option, "carries on past a skipped step"
    both = options + [opt("build well room")]
    assert rulebook.next_step(book, {}, both, skipped={"build well room"})[0] == "build well room", "taken once possible"
    # B: meals are a stat; a cooking rule is held by meals arriving, not by the drink it watches
    assert "meals" in rulebook.STATS and rulebook.RULE_NOTES["meals"] == "prepared meals only"
    rule = {"stat": "drink", "is": "below", "number": 5, "do": "make kitchen prepare_easy_meal"}
    run, stats = {}, {"drink": 0, "meals": 0}
    for day in range(3):
        rulebook.acted(run, rule, 0, day, stats)
    entry = run[rulebook.name(rule)]
    assert rulebook.held(rule, entry, 0, {"drink": 0, "meals": 0}), "no meals came: held"
    assert not rulebook.held(rule, entry, 0, {"drink": 0, "meals": 6}), "meals came: not held"
    still = {"stat": "drink", "is": "below", "number": 5, "do": "build still room"}
    other = {}
    for day in range(3):
        rulebook.acted(other, still, 0, day, {"drink": 0, "meals": 9})
    assert rulebook.held(still, other[rulebook.name(still)], 0, {"drink": 0, "meals": 9}), "stills: as before"
    # C: a rethink paragraph is not a lesson
    notebook = {"lessons": [{"text": "I am struggling.", "own": True}, {"text": "A real lesson.", "own": True}]}
    assert overseer.drop_rethinks(notebook, {"thoughts": [{"thought": "I am struggling."}]}) == 1
    assert [x["text"] for x in notebook["lessons"]] == ["A real lesson."]
    # D: a note to yourself is shown
    overseer.PLAN["text"] = "Order mechanisms at the mechanic."
    seen = {"stocks": {k: 0 for k in ("drink", "meals", "raw food")}, "named": {}, "options": [], "buildings": {}, "rooms": [], "map": "", "situation": []}
    prompt = overseer.prompt_for(seen, {"population": 7, "idle": 0, "dead": []}, [], [], 1)
    assert "Your note to yourself, from earlier: Order mechanisms at the mechanic." in prompt
    overseer.PLAN["text"] = ""
    assert "Your note to yourself" not in overseer.prompt_for(seen, {"population": 7, "idle": 0, "dead": []}, [], [], 1)
    # E: seeds
    assert overseer.have_note({"seeds": 56}) == " (you have 56 seeds)"
    assert overseer.have_note({"seeds": 1}) == " (you have 1 seed)"
    print("gaps ok")


if __name__ == "__main__":
    main()
