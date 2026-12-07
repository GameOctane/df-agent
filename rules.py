"""Deciders. Each takes the fort summary and returns a list of actions to try.

An action is a tuple for fort.act, e.g. ("brew", 5). A model or a chat vote can
later replace any of these without touching the rest.
"""
import notebook


def none(summary):
    """Baseline: never do anything."""
    return []


def basic(habits=("food", "drink")):
    """Set up a still, a carpenter and a farm, then keep drink and food topped up.

    habits limits it to some of that, for a learner that has not learned the rest."""
    done = set()
    last = {}

    def every(name, summary, days):
        now = summary["year"] * 336 + summary["tick"] // 1200
        if now - last.get(name, -days) >= days:
            last[name] = now
            return True
        return False

    def decide(s):
        actions = []
        if "drink" in habits and not done:
            done.add("setup")
            actions += [("autochop",), ("workshop", "carpenter"), ("workshop", "still")]
        if "food" in habits and every("farm", s, 7):  # dig, then plot, then keep it planted
            actions.append(("farm",))
        if "food" in habits and every("gather", s, 28):
            actions.append(("gather",))
        if "drink" in habits and s["drink"] < 10 * s["population"] and every("brew", s, 4):
            if s["empty_barrels"] < 3:
                actions.append(("barrel", 3))
            actions.append(("brew", 3))
        if "food" in habits and s["meals"] + s["raw_food"] < 5 * s["population"] and every("gather-food", s, 7):
            actions.append(("gather",))
        return actions

    return decide


def learner():
    """Does only what the notebook has taught it. A blank notebook means it does nothing."""
    return basic(notebook.habits(notebook.load()))


# Each entry makes a fresh decider for one run.
DECIDERS = {"none": lambda: none, "basic": basic, "learner": learner}
